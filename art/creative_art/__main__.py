"""Art desktop application – klassischer Aufbau: Werkzeugleiste links, Optionsleiste oben,
Paletten rechts (Navigator, Farbe/Farbfelder/Pinsel, Ebenen, Protokoll)."""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

import math
import sys
from pathlib import Path

from PySide6.QtCore import QEvent, QPoint, QPointF, QRectF, QSignalBlocker, QSize, Qt, QTimer
from PySide6.QtGui import QAction, QActionGroup, QColor, QIcon, QImageReader, QKeySequence, QPainter, QPainterPath, QPalette, QPixmap
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QColorDialog, QComboBox, QDialog, QDialogButtonBox, QDockWidget, QFileDialog,
    QFormLayout, QGridLayout, QHBoxLayout, QInputDialog, QLabel, QListWidget, QListWidgetItem, QMainWindow,
    QMessageBox, QScrollArea, QSlider, QSpinBox, QTabBar, QTabWidget, QToolBar, QToolButton, QVBoxLayout, QWidget,
)
try:  # Graphit-Dialoge von Gibeon OS statt der Qt-Standarddialoge
    from creative_dialogs import QColorDialog, QFileDialog, QInputDialog, QMessageBox
except ImportError:
    pass

from .brushpanel import BRUSH_FILTER, BrushPanel
from .canvas import Canvas
from .document import Document, MAX_SIDE, apply_alpha, check_size, read_image, transparent
from .panels import (
    ColorPanel, Header, HistoryList, NavigatorView, Ruler, SwatchPanel, ToolBox, indicator_files,
    layer_thumbnail, svg_icon,
)
from .transform import TransformDialog

try:  # Design (Graphit/Porzellan) und Akzentfarbe von Gibeon OS
    from creative_look import install as _look_install, themed as T
    _look_install()
except ImportError:
    def T(value):
        return value


PROJECT = tr("Art (*.cart)")
IMAGES = tr("Bilder (*.png *.jpg *.jpeg *.webp *.bmp *.tif *.tiff *.gif)")
HANDLED_ERRORS = (OSError, ValueError, RuntimeError)

# (Schlüssel, Name, Kürzel, Symbol) – Reihenfolge wie in klassischen Bildprogrammen, zwei Spalten
TOOLS = (
    ("move", tr("Ebene verschieben"), "V", '<path d="M12 3v18M3 12h18m-12-6 3-3 3 3m-9 3-3 3 3 3m3 3 3 3 3-3m3-9 3 3-3 3"/>'),
    ("rectangle", tr("Rechteckauswahl"), "M", '<rect x="4" y="5" width="16" height="14" stroke-dasharray="2 3"/>'),
    ("ellipse", tr("Ellipsenauswahl"), "O", '<ellipse cx="12" cy="12" rx="8" ry="7" stroke-dasharray="2 3"/>'),
    ("lasso", "Lasso", "L", '<path d="M8 17c-8 0-6-12 4-12 11 0 12 13 2 13-4 0-7-3-8-1s1 4 5 3"/>'),
    ("crop", tr("Zuschneiden"), "C", '<path d="M7 3v14h14M3 7h14v14m-7-7 9-9"/>'),
    ("picker", tr("Pipette"), "I", '<path d="m9 9 6 6m-4-5 6-6a2 2 0 0 1 3 3l-6 6m-4-3-6 7v3h3l7-6"/>'),
    ("clone", tr("Kopierstempel"), "S", '<path d="M5 18h14v3H5zm1-3c0-3 4-2 4-5L9 6a3 3 0 0 1 6 0l-1 4c0 3 4 2 4 5z"/>'),
    ("brush", tr("Pinsel"), "B", '<path d="m10 14 8-10q3-2 2 2l-6 11m-4-3c-4 0-2 5-6 6 4 2 9 0 10-3z"/>'),
    ("eraser", tr("Radierer"), "E", '<path d="m4 14 9-10 7 6-8 10H9zm3-4 8 7m-4 3h10"/>'),
    ("smudge", tr("Wischfinger"), "W", '<path d="M9 21v-7l-3-3a2 2 0 0 1 3-3l2 2V4a2 2 0 0 1 4 0v6l3 1c2 1 2 3 1 5l-2 5"/>'),
    ("bucket", tr("Füllwerkzeug"), "G", '<path d="m5 11 7-7 7 7-7 7zm0 0h14m1 4s-2 2.5-2 3.5a2 2 0 0 0 4 0c0-1-2-3.5-2-3.5"/>'),
    ("gradient", tr("Verlauf"), "Shift+G", '<rect x="4" y="5" width="16" height="14"/><path d="M8 5v14m4-14v14m4-14v14" stroke-opacity=".5"/>'),
    ("mask_hide", tr("Maske: ausblenden"), None, '<rect x="4" y="5" width="16" height="14"/><path d="M8 12h8"/>'),
    ("mask_show", tr("Maske: einblenden"), None, '<rect x="4" y="5" width="16" height="14"/><path d="M8 12h8m-4-4v8"/>'),
    ("line", tr("Linie"), "U", '<path d="m5 19 14-14"/>'),
    ("box", tr("Rechteck zeichnen"), "R", '<rect x="4" y="5" width="16" height="14"/>'),
    ("oval", tr("Ellipse zeichnen"), "P", '<ellipse cx="12" cy="12" rx="8" ry="7"/>'),
    ("hand", tr("Hand"), "H", '<path d="M8 12V6a1.5 1.5 0 0 1 3 0v5m0 0V4a1.5 1.5 0 0 1 3 0v7m0 0V6a1.5 1.5 0 0 1 3 0v8c0 4-3 7-6 7-3 0-5-2-7-6a1.5 1.5 0 0 1 3-1l1 2"/>'),
    ("zoom", tr("Zoom"), "Z", '<circle cx="10" cy="10" r="6"/><path d="m15 15 6 6M7.5 10h5M10 7.5v5"/>'),
)
VIEW_TOOLS = {"hand", "zoom"}

# Porzellan/Graphit über themed(): hier stehen Graphit-Werte, creative_look übersetzt sie
STYLE = """
QMainWindow, QMainWindow > QWidget { background: #12151b; }
QMenuBar { background: #171a22; border-bottom: 1px solid #2a303d; padding: 2px 6px; }
QMenuBar::item { padding: 5px 10px; border-radius: 4px; background: transparent; }
QMenuBar::item:selected { background: #2a3a5c; }
QMenu { background: #1c2029; border: 1px solid #2a303d; padding: 4px; }
QMenu::item { padding: 6px 26px 6px 18px; border-radius: 4px; }
QMenu::item:selected { background: #8fb3ff; color: #12151b; }
QMenu::separator { height: 1px; background: #2a303d; margin: 4px 8px; }
QToolBar#options { background: #171a22; border: none; border-bottom: 1px solid #2a303d; spacing: 6px; padding: 4px 10px; }
QToolBar#options QLabel { padding: 0 2px; }
QToolBar#options QSpinBox, QToolBar#options QComboBox { background: #1c2029; border: 1px solid #3a4252; border-radius: 5px; padding: 2px 6px; min-height: 20px; }
QToolBar#tools { background: #1c2029; border: none; border-right: 1px solid #2a303d; padding: 0; }
QWidget#toolbox QToolButton { border: 1px solid transparent; border-radius: 4px; }
QWidget#toolbox QToolButton:hover { background: #232836; }
QWidget#toolbox QToolButton:checked { background: #2a3a5c; border-color: #8fb3ff; }
QFrame#grip { border-top: 1px dotted #6f7a92; border-bottom: 1px dotted #6f7a92; margin: 0 12px; }
QTabBar#docTabs { background: #171a22; }
QTabBar#docTabs::tab { background: #1c2029; border: 1px solid #2a303d; border-bottom: none; padding: 5px 14px; margin: 4px 2px 0 6px; border-top-left-radius: 5px; border-top-right-radius: 5px; }
QScrollArea#docArea { background: #101218; border: 0; }
QDockWidget { titlebar-close-icon: none; }
QDockWidget::title { background: #232836; padding: 5px 10px; border-bottom: 1px solid #2a303d; text-align: left; }
QDockWidget > QWidget { background: #1c2029; }
QMainWindow::separator { background: #2a303d; width: 1px; height: 1px; }
QTabBar::tab:!selected { color: #9aa6c4; }
QMainWindow QTabBar::tab { background: #232836; border: 1px solid #2a303d; padding: 5px 12px; }
QMainWindow QTabBar::tab:selected { background: #1c2029; font-weight: bold; border-bottom-color: #1c2029; }
QListWidget#layers, QListWidget#history { background: #1c2029; border: none; outline: none; }
QListWidget#layers::item { height: 40px; border-bottom: 1px solid #2a303d; padding-left: 4px; }
QListWidget#layers::item:selected { background: #8fb3ff; color: #12151b; }
QListWidget#history::item { padding: 3px 6px; }
QListWidget#history::item:selected { background: #2a3a5c; color: #dce6ff; font-weight: bold; }
QWidget#layerBar { border-top: 1px solid #2a303d; }
QWidget#layerBar QToolButton, QWidget#layerTop QToolButton { border: none; border-radius: 4px; padding: 3px; }
QWidget#layerBar QToolButton:hover { background: #232836; }
QWidget#layerTop { border-bottom: 1px solid #2a303d; }
QSpinBox, QLineEdit { background: #1c2029; border: 1px solid #3a4252; border-radius: 4px; padding: 2px 4px; }
QStatusBar { background: #171a22; border-top: 1px solid #2a303d; color: #9aa6c4; }
QStatusBar QLabel { color: #9aa6c4; padding: 0 8px; }
QStatusBar QLabel#zoomStatus { background: #1c2029; border: 1px solid #2a303d; border-radius: 3px; padding: 0 6px; }
"""


def megabytes(count):
    return f"{count / 1048576:.1f} MB".replace(".", ",")


class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.path = None
        self.source_name = ""
        self.tool_label = tr("Pinsel")
        self.bg_color = QColor("#ffffff")
        self._pan = None
        self._thumbs = {}
        self.canvas = Canvas(Document(transparent(QSize(1000, 700))))
        self.resize(1440, 900)
        self.setDockOptions(QMainWindow.DockOption.AnimatedDocks | QMainWindow.DockOption.AllowTabbedDocks)
        self.setTabPosition(Qt.DockWidgetArea.RightDockWidgetArea, QTabWidget.TabPosition.North)
        self.make_document_area()
        self.setAcceptDrops(True)
        self.make_actions()
        self.make_brushes()
        self.make_panels()
        self.make_status()
        self.canvas.changed.connect(self.refresh)
        self.canvas.zoomChanged.connect(self.sync_zoom)
        self.canvas.colorChanged.connect(self.update_color)
        self.canvas.hint.connect(lambda text: self.statusBar().showMessage(text, 5000))
        self.canvas.installEventFilter(self)
        self.preview_timer = QTimer(self, singleShot=True, interval=220)
        self.preview_timer.timeout.connect(self.update_previews)
        self.update_color()
        self.refresh()

    @property
    def doc(self):
        return self.canvas.document

    # ---- Aufbau ----------------------------------------------------------------------------

    def make_document_area(self):
        self.scroll = QScrollArea()
        self.scroll.setObjectName("docArea")
        self.scroll.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.scroll.setWidget(self.canvas)
        self.doc_tabs = QTabBar()
        self.doc_tabs.setObjectName("docTabs")
        self.doc_tabs.setDocumentMode(True)
        self.doc_tabs.setExpanding(False)
        self.doc_tabs.addTab("")
        self.hruler = Ruler(Qt.Orientation.Horizontal, self.canvas)
        self.vruler = Ruler(Qt.Orientation.Vertical, self.canvas)
        corner = QWidget()
        corner.setFixedSize(Ruler.THICK, Ruler.THICK)
        corner.setStyleSheet("QWidget { background: #171a22; }")
        area = QWidget()
        grid = QGridLayout(area)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(0)
        grid.addWidget(self.doc_tabs, 0, 0, 1, 2)
        grid.addWidget(corner, 1, 0)
        grid.addWidget(self.hruler, 1, 1)
        grid.addWidget(self.vruler, 2, 0)
        grid.addWidget(self.scroll, 2, 1)
        self.rulers = [corner, self.hruler, self.vruler]
        for bar in (self.scroll.horizontalScrollBar(), self.scroll.verticalScrollBar()):
            bar.valueChanged.connect(self.view_moved)
            bar.rangeChanged.connect(self.view_moved)
        self.setCentralWidget(area)

    def action(self, label, callback, shortcut=None, menu=None, toolbar=None):
        action = QAction(label, self)
        action.triggered.connect(callback)
        if shortcut:
            action.setShortcut(shortcut)
        if menu:
            menu.addAction(action)
        else:
            self.addAction(action)
        if toolbar:
            toolbar.addAction(action)
        return action

    def make_actions(self):
        standard = QKeySequence.StandardKey
        bar = self.menuBar()
        file = bar.addMenu(tr("&Datei"))
        edit = bar.addMenu(tr("&Bearbeiten"))
        image = bar.addMenu(tr("B&ild"))
        layer = bar.addMenu(tr("&Ebene"))
        select = bar.addMenu(tr("&Auswahl"))
        view = bar.addMenu(tr("&Ansicht"))
        self.window_menu = bar.addMenu(tr("&Fenster"))
        helpmenu = bar.addMenu(tr("&Hilfe"))

        self.action(tr("Neu …"), self.new, standard.New, file)
        self.action(tr("Öffnen …"), self.open, standard.Open, file)
        file.addSeparator()
        self.action(tr("Projekt speichern"), self.save, standard.Save, file)
        self.action(tr("Projekt speichern unter …"), self.save_as, standard.SaveAs, file)
        self.action(tr("PNG exportieren …"), self.export, "Ctrl+Shift+E", file)
        file.addSeparator()
        self.action(tr("Pinsel laden (.abr, .gbr, Bild) …"), lambda: self.brush_panel.import_brushes(), menu=file)
        file.addSeparator()
        self.action(tr("Beenden"), self.close, standard.Quit, file)

        self.undo_action = self.action(tr("Rückgängig"), lambda: self.history(True), standard.Undo, edit)
        self.redo_action = self.action(tr("Wiederholen"), lambda: self.history(False), standard.Redo, edit)
        edit.addSeparator()
        self.cut_action = self.action(tr("Auswahl ausschneiden"), self.cut, standard.Cut, edit)
        self.copy_action = self.action(tr("Auswahl kopieren"), self.copy, standard.Copy, edit)
        self.action(tr("Bild als Ebene einfügen"), self.paste, standard.Paste, edit)
        self.delete_action = self.action(tr("Auswahl löschen"), self.delete_selection, "Delete", edit)
        edit.addSeparator()
        self.action(tr("Mit Vordergrundfarbe füllen"), self.fill, "Alt+Backspace", edit)
        self.transform_action = self.action(tr("Ebene frei transformieren …"), self.transform_layer, "Ctrl+T", edit)

        self.crop_action = self.action(tr("Auf Auswahl zuschneiden"), self.crop, "Return", image)
        image.addAction(self.transform_action)

        self.action(tr("Neue Ebene"), lambda: self.add_layer(), "Ctrl+Shift+N", layer)
        self.action(tr("Bild als Ebene öffnen …"), self.import_layer, menu=layer)
        self.action(tr("Ebene umbenennen …"), lambda: self.rename_layer(self.layers.currentItem()), menu=layer)
        layer.addSeparator()
        self.action(tr("Ebene nach oben"), lambda: self.move_layer(1), "Ctrl+]", layer)
        self.action(tr("Ebene nach unten"), lambda: self.move_layer(-1), "Ctrl+[", layer)
        layer.addSeparator()
        self.add_mask_action = self.action(tr("Ebenenmaske hinzufügen"), self.add_mask, menu=layer)
        self.remove_mask_action = self.action(tr("Ebenenmaske entfernen"), self.remove_mask, menu=layer)
        layer.addSeparator()
        self.action(tr("Aktive Ebene entfernen"), self.remove_layer, menu=layer)

        self.action(tr("Alles auswählen"), self.select_all, standard.SelectAll, select)
        self.action(tr("Auswahl aufheben"), self.deselect, "Ctrl+D", select)
        self.action(tr("Auswahl aufheben"), self.deselect, "Escape")
        select.addSeparator()
        self.action(tr("Weiche Auswahlkante …"), self.ask_feather, "Alt+Ctrl+D", select)

        self.action(tr("Vergrößern"), lambda: self.canvas.set_zoom(self.canvas.zoom * 1.25), "Ctrl++", view)
        self.action(tr("Verkleinern"), lambda: self.canvas.set_zoom(self.canvas.zoom * .8), "Ctrl+-", view)
        self.action(tr("Einpassen"), self.fit, "Ctrl+0", view)
        self.action("100 %", lambda: self.canvas.set_zoom(1), "Ctrl+1", view)
        view.addSeparator()
        self.rulers_action = self.action(tr("Lineale"), self.toggle_rulers, "Ctrl+R", view)
        self.rulers_action.setCheckable(True)
        self.rulers_action.setChecked(True)

        self.action(tr("Tastenkürzel"), self.show_shortcuts, "F1", helpmenu)

        self.action(tr("Farben tauschen"), self.swap_colors, "X")
        self.action(tr("Standardfarben"), self.reset_colors, "D")

        # Werkzeugleiste links (zwei Spalten)
        group = QActionGroup(self)
        self.tool_actions = {}
        for key, label, shortcut, shape in TOOLS:
            action = self.action(label, lambda checked, tool=key, name=label: self.select_tool(tool, name), shortcut)
            action.setIcon(svg_icon(shape))
            action.setToolTip(f"{label} ({shortcut})" if shortcut else label)
            action.setCheckable(True)
            group.addAction(action)
            action.setChecked(key == self.canvas.tool)
            self.tool_actions[key] = action
        tools = QToolBar(tr("Werkzeuge"))
        tools.setObjectName("tools")
        tools.setMovable(False)
        self.toolbox = ToolBox(list(self.tool_actions.values()))
        self.toolbox.colors.foregroundClicked.connect(self.choose_color)
        self.toolbox.colors.backgroundClicked.connect(self.choose_background)
        self.toolbox.colors.swapRequested.connect(self.swap_colors)
        self.toolbox.colors.resetRequested.connect(self.reset_colors)
        tools.addWidget(self.toolbox)
        self.addToolBar(Qt.ToolBarArea.LeftToolBarArea, tools)

        # Optionsleiste oben – zeigt, was das gewählte Werkzeug kann
        options = QToolBar(tr("Werkzeugoptionen"))
        options.setObjectName("options")
        options.setMovable(False)
        self.addToolBar(Qt.ToolBarArea.TopToolBarArea, options)
        self.tool_icon = QLabel()
        options.addWidget(self.tool_icon)
        self.tool_name = QLabel(tr("Pinsel"))
        self.tool_name.setMinimumWidth(118)
        self.tool_name.setStyleSheet("QLabel { font-weight: bold; }")
        options.addWidget(self.tool_name)
        options.addSeparator()
        self.brush_button = QToolButton()
        self.brush_button.setToolTip(tr("Pinsel wählen und einstellen"))
        self.brush_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        self.brush_button.clicked.connect(lambda: (self.brush_dock.show(), self.brush_dock.raise_()))
        self.brush_widgets = [options.addWidget(QLabel(tr("Pinsel:"))), options.addWidget(self.brush_button)]
        self.size_label = QLabel(tr("  Größe "))
        self.size_spin = QSpinBox()
        self.size_spin.setRange(1, 2500)
        self.size_spin.setSuffix(" px")
        self.size_spin.setValue(self.canvas.diameter)
        self.size_spin.valueChanged.connect(lambda value: setattr(self.canvas, "diameter", value))
        self.opacity_label = QLabel(tr("  Deckkraft "))
        self.opacity_spin = QSpinBox()
        self.opacity_spin.setRange(1, 100)
        self.opacity_spin.setSuffix(" %")
        self.opacity_spin.setValue(self.canvas.opacity)
        self.opacity_spin.valueChanged.connect(lambda value: setattr(self.canvas, "opacity", value))
        self.paint_widgets = [options.addWidget(self.size_label), options.addWidget(self.size_spin),
                              options.addWidget(self.opacity_label), options.addWidget(self.opacity_spin)]
        self.flow_label = QLabel(tr("  Fluss "))
        self.flow_spin = QSpinBox()
        self.flow_spin.setRange(1, 100)
        self.flow_spin.setSuffix(" %")
        self.flow_spin.valueChanged.connect(self.set_flow)
        self.brush_widgets += [options.addWidget(self.flow_label), options.addWidget(self.flow_spin)]
        # Füllwerkzeug
        tolerance = QSpinBox()
        tolerance.setRange(0, 255)
        tolerance.setValue(self.canvas.tolerance)
        tolerance.valueChanged.connect(lambda value: setattr(self.canvas, "tolerance", value))
        contiguous = QCheckBox(tr("Benachbart"))
        contiguous.setChecked(self.canvas.contiguous)
        contiguous.toggled.connect(lambda value: setattr(self.canvas, "contiguous", value))
        self.bucket_widgets = [options.addWidget(QLabel(tr("  Toleranz "))), options.addWidget(tolerance),
                               options.addWidget(contiguous)]
        # Verlauf
        kind = QComboBox()
        kind.addItem("Linear", "linear")
        kind.addItem("Radial", "radial")
        kind.currentIndexChanged.connect(lambda _i: setattr(self.canvas, "gradient_kind", kind.currentData()))
        self.gradient_widgets = [options.addWidget(QLabel(tr("  Verlauf: Vordergrund → transparent "))),
                                 options.addWidget(kind)]
        # Auswahlwerkzeuge
        self.feather_spin = QSpinBox()
        self.feather_spin.setRange(0, 100)
        self.feather_spin.setSuffix(" px")
        self.feather_spin.valueChanged.connect(self.set_feather)
        self.select_widgets = [options.addWidget(QLabel(tr("  Weiche Kante "))), options.addWidget(self.feather_spin),
                               options.addAction(tr("Auswahl zuschneiden"), self.crop)]
        # Hand und Zoom
        self.view_widgets = [options.addAction("100 %", lambda: self.canvas.set_zoom(1)),
                             options.addAction(tr("Einpassen"), self.fit),
                             options.addAction(tr("Vergrößern"), lambda: self.canvas.set_zoom(self.canvas.zoom * 1.25)),
                             options.addAction(tr("Verkleinern"), lambda: self.canvas.set_zoom(self.canvas.zoom * .8))]
        for spin in (self.size_spin, self.opacity_spin, self.flow_spin, tolerance, self.feather_spin):
            spin.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
            spin.setMinimumWidth(64)
            spin.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.canvas.presetChanged.connect(self.sync_preset)
        self.set_tool_icon("brush")

    def dock(self, title, widget, name):
        dock = QDockWidget(title, self)
        dock.setObjectName(name)
        dock.setWidget(widget)
        dock.setFeatures(QDockWidget.DockWidgetFeature.DockWidgetMovable
                         | QDockWidget.DockWidgetFeature.DockWidgetFloatable
                         | QDockWidget.DockWidgetFeature.DockWidgetClosable)
        self.window_menu.addAction(dock.toggleViewAction())
        return dock

    def make_brushes(self):
        self.brush_panel = BrushPanel(self.canvas, self)
        holder = QScrollArea()              # in der Registerkarte scrollbar statt hoch
        holder.setWidgetResizable(True)
        holder.setFrameShape(QScrollArea.Shape.NoFrame)
        holder.setWidget(self.brush_panel)
        self.brush_dock = self.dock(tr("Pinsel"), holder, "brushes")
        self.sync_preset()

    def make_panels(self):
        area = Qt.DockWidgetArea.RightDockWidgetArea
        # Navigator
        nav = QWidget()
        layout = QVBoxLayout(nav)
        layout.setContentsMargins(8, 8, 8, 8)
        self.navigator = NavigatorView()
        self.navigator.moveTo.connect(self.center_on)
        layout.addWidget(self.navigator, 1)
        row = QHBoxLayout()
        self.zoom_label = QLabel("100 %")
        self.zoom_label.setMinimumWidth(48)
        self.zoom_slider = QSlider(Qt.Orientation.Horizontal)
        self.zoom_slider.setAccessibleName("Zoom")
        self.zoom_slider.setRange(-400, 300)
        self.zoom_slider.setSingleStep(5)
        self.zoom_slider.setPageStep(25)
        self.zoom_slider.valueChanged.connect(lambda value: self.canvas.set_zoom(2 ** (value / 100)))
        row.addWidget(self.zoom_label)
        row.addWidget(self.zoom_slider, 1)
        layout.addLayout(row)
        self.nav_dock = self.dock(tr("Navigator"), nav, "navigator")
        self.addDockWidget(area, self.nav_dock)

        # Farbe, Farbfelder und Pinsel als Registerkarten
        self.color_panel = ColorPanel()
        self.color_panel.colorPicked.connect(self.set_foreground)
        self.color_dock = self.dock(tr("Farbe"), self.color_panel, "color")
        swatches = SwatchPanel()
        swatches.foregroundPicked.connect(self.set_foreground)
        swatches.backgroundPicked.connect(self.set_background)
        self.swatch_dock = self.dock(tr("Farbfelder"), swatches, "swatches")
        self.addDockWidget(area, self.color_dock)
        self.tabifyDockWidget(self.color_dock, self.swatch_dock)
        self.tabifyDockWidget(self.swatch_dock, self.brush_dock)
        self.color_dock.raise_()

        # Ebenen
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        top = QWidget()
        top.setObjectName("layerTop")
        row = QHBoxLayout(top)
        row.setContentsMargins(10, 6, 10, 6)
        row.addWidget(QLabel(tr("Deckkraft:")))
        self.layer_opacity = QSlider(Qt.Orientation.Horizontal)
        self.layer_opacity.setAccessibleName(tr("Ebenendeckkraft"))
        self.layer_opacity.setRange(0, 100)
        self.layer_opacity.setTracking(False)   # ein Ziehen ist ein rückgängig machbarer Schritt
        self.layer_opacity.valueChanged.connect(self.set_layer_opacity)
        self.layer_opacity_label = QLabel("100 %")
        self.layer_opacity_label.setMinimumWidth(40)
        self.layer_opacity.sliderMoved.connect(lambda v: self.layer_opacity_label.setText(f"{v} %"))
        row.addWidget(self.layer_opacity, 1)
        row.addWidget(self.layer_opacity_label)
        layout.addWidget(top)
        self.layers = QListWidget()
        self.layers.setObjectName("layers")
        self.layers.setIconSize(QSize(36, 26))
        on, off = indicator_files()
        self.layers.setStyleSheet(f"QListWidget#layers::indicator {{ width: 18px; height: 18px; margin: 0 6px 0 4px; }}"
                                  f"QListWidget#layers::indicator:checked {{ image: url({on}); }}"
                                  f"QListWidget#layers::indicator:unchecked {{ image: url({off}); }}")
        self.layers.currentRowChanged.connect(self.activate_layer)
        self.layers.itemChanged.connect(self.toggle_visibility)
        self.layers.itemDoubleClicked.connect(self.rename_layer)
        layout.addWidget(self.layers, 1)
        bar = QWidget()
        bar.setObjectName("layerBar")
        row = QHBoxLayout(bar)
        row.setContentsMargins(8, 3, 8, 3)
        row.addStretch(1)
        for tip, shape, callback in (
            (tr("Ebenenmaske hinzufügen"), '<rect x="3" y="5" width="18" height="14"/><circle cx="12" cy="12" r="4"/>', self.add_mask),
            (tr("Bild als Ebene öffnen"), '<rect x="3" y="5" width="18" height="14"/><path d="m3 16 5-5 4 4 3-3 6 6"/>', self.import_layer),
            (tr("Ebene nach oben"), '<path d="M12 19V5m-6 6 6-6 6 6"/>', lambda: self.move_layer(1)),
            (tr("Ebene nach unten"), '<path d="M12 5v14m-6-6 6 6 6-6"/>', lambda: self.move_layer(-1)),
            (tr("Neue Ebene"), '<path d="M7 3h10l4 4v14H7z M14 10v8m-4-4h8"/>', lambda: self.add_layer()),
            (tr("Aktive Ebene entfernen"), '<path d="M4 7h16M9 7V4h6v3m-8 0 1 13h8l1-13"/>', self.remove_layer),
        ):
            button = QToolButton()
            button.setIcon(svg_icon(shape, 18))
            button.setToolTip(tip)
            button.setAccessibleName(tip)
            button.clicked.connect(lambda _c=False, f=callback: f())
            row.addWidget(button)
        layout.addWidget(bar)
        self.layer_dock = self.dock(tr("Ebenen"), panel, "layers")
        self.addDockWidget(area, self.layer_dock)

        # Protokoll
        self.history_list = HistoryList()
        self.history_list.jump.connect(self.go_to_history)
        self.history_dock = self.dock(tr("Protokoll"), self.history_list, "history")
        self.addDockWidget(area, self.history_dock)

        # Registerkarten zeigen schon den Namen – keine zweite Titelleiste darunter
        for dock in (self.color_dock, self.swatch_dock, self.brush_dock):
            dock.setTitleBarWidget(QWidget())
        self.layer_dock.setMinimumHeight(220)
        self.show_options(self.canvas.tool)

    def showEvent(self, event):
        super().showEvent(event)
        if not getattr(self, "_arranged", False):
            self._arranged = True
            QTimer.singleShot(0, self.arrange_docks)

    def arrange_docks(self):
        self.resizeDocks([self.nav_dock, self.color_dock, self.layer_dock, self.history_dock],
                         [190, 190, 360, 170], Qt.Orientation.Vertical)
        self.resizeDocks([self.layer_dock], [300], Qt.Orientation.Horizontal)

    def make_status(self):
        status = self.statusBar()
        self.zoom_status = QLabel()
        self.zoom_status.setObjectName("zoomStatus")
        self.doc_status = QLabel()
        self.size_status = QLabel()
        for label in (self.zoom_status, self.doc_status, self.size_status):
            status.addPermanentWidget(label)

    # ---- Anzeige ---------------------------------------------------------------------------

    def refresh(self):
        self.canvas.update()
        if self.canvas.raster_size != self.doc.size:
            self.canvas.set_zoom(self.canvas.zoom)
        with QSignalBlocker(self.layers):
            self.layers.clear()
            for index in reversed(range(len(self.doc.layers))):
                layer = self.doc.layers[index]
                item = QListWidgetItem(layer.name + (tr("  ·  Maske") if layer.mask is not None else ""))
                item.setData(Qt.ItemDataRole.UserRole, index)
                item.setCheckState(Qt.CheckState.Checked if layer.visible else Qt.CheckState.Unchecked)
                item.setIcon(self.thumbnail(layer))
                self.layers.addItem(item)
            self.layers.setCurrentRow(len(self.doc.layers) - 1 - self.doc.active)
        with QSignalBlocker(self.layer_opacity):
            self.layer_opacity.setValue(self.doc.layer.opacity)
        with QSignalBlocker(self.feather_spin):
            self.feather_spin.setValue(self.doc.feather)
        self.add_mask_action.setEnabled(self.doc.layer.mask is None)
        self.remove_mask_action.setEnabled(self.doc.layer.mask is not None)
        self.transform_action.setEnabled(self.doc.layer.visible)
        self.layer_opacity_label.setText(f"{self.doc.layer.opacity} %")
        self.undo_action.setEnabled(bool(self.doc.undo))
        self.redo_action.setEnabled(bool(self.doc.redo))
        has_selection = not self.doc.selection_bounds().isEmpty()
        self.copy_action.setEnabled(has_selection)
        self.cut_action.setEnabled(has_selection and self.doc.layer.visible)
        self.delete_action.setEnabled(self.cut_action.isEnabled())
        self.crop_action.setEnabled(has_selection)
        done, undone = self.doc.history_names()
        self.history_list.show_history(self.source_name or tr("Neues Bild"), done, undone)
        self.setWindowTitle(f"{self.source_name or tr('Unbenannt')}[*] – Art")
        self.setWindowModified(self.doc.modified)
        self.update_status()
        self.preview_timer.start()

    def thumbnail(self, layer):
        key = (layer.image.cacheKey(), layer.mask.cacheKey() if layer.mask is not None else 0)
        icon = self._thumbs.get(key)
        if icon is None:
            if len(self._thumbs) > 200:
                self._thumbs.clear()
            icon = self._thumbs[key] = layer_thumbnail(layer)
        return icon

    def update_previews(self):
        self.navigator.set_image(self.doc.render())
        self.view_moved()

    def view_moved(self, *_args):
        if not hasattr(self, "navigator"):
            return
        viewport = self.scroll.viewport()
        zoom = self.canvas.zoom
        top_left = self.canvas.mapFrom(viewport, QPoint(0, 0))
        self.navigator.set_view(QRectF(top_left.x() / zoom, top_left.y() / zoom,
                                       viewport.width() / zoom, viewport.height() / zoom))
        self.hruler.update()
        self.vruler.update()

    def center_on(self, point):
        zoom = self.canvas.zoom
        viewport = self.scroll.viewport()
        self.scroll.horizontalScrollBar().setValue(round(point.x() * zoom - viewport.width() / 2))
        self.scroll.verticalScrollBar().setValue(round(point.y() * zoom - viewport.height() / 2))

    def sync_zoom(self, zoom):
        with QSignalBlocker(self.zoom_slider):
            self.zoom_slider.setValue(round(100 * math.log2(zoom)))
        self.zoom_label.setText(f"{zoom:.0%}")
        self.update_status()
        QTimer.singleShot(0, self.view_moved)

    def update_status(self):
        size = self.doc.size
        zoom = f"{self.canvas.zoom * 100:.2f}".rstrip("0").rstrip(".").replace(".", ",") + " %"
        flat = size.width() * size.height() * 4
        layered = sum(flat * (2 if layer.mask is not None else 1) for layer in self.doc.layers)
        self.zoom_status.setText(zoom)
        self.doc_status.setText(tr("Dok: {v0} / {v1}", v0=megabytes(flat), v1=megabytes(layered)))
        self.size_status.setText(f"{size.width()} × {size.height()} px")
        self.doc_tabs.setTabText(0, f"{self.source_name or tr('Unbenannt')} @ {zoom} ({self.doc.layer.name}, RGB/8)")

    def toggle_rulers(self, visible):
        for widget in self.rulers:
            widget.setVisible(visible)

    def set_tool_icon(self, tool):
        action = self.tool_actions.get(tool)
        if action is not None:
            self.tool_icon.setPixmap(action.icon().pixmap(20, 20))

    def select_tool(self, tool, name=""):
        self.canvas.set_tool(tool)
        if tool == "hand":
            self.canvas.setCursor(Qt.CursorShape.OpenHandCursor)
        elif tool == "zoom":
            self.canvas.setCursor(Qt.CursorShape.PointingHandCursor)
        if name:
            self.tool_name.setText(name)
            self.tool_label = name
            self.doc.label_hint = name
        self.set_tool_icon(tool)
        self.show_options(tool)
        if tool == "bucket":
            self.statusBar().showMessage(tr("Füllwerkzeug: klicken, um zusammenhängende Flächen ähnlicher Farbe zu füllen."), 6000)
        elif tool == "gradient":
            self.statusBar().showMessage(tr("Verlauf: von Start- zu Endpunkt ziehen."), 6000)
        elif tool == "smudge":
            self.statusBar().showMessage(tr("Wischfinger: Farbe verwischen – „Fluss“ ist die Stärke."), 6000)
        elif tool == "zoom":
            self.statusBar().showMessage(tr("Zoom: Klick vergrößert, Alt + Klick verkleinert."), 6000)
        elif tool == "hand":
            self.statusBar().showMessage(tr("Hand: ziehen, um den Ausschnitt zu verschieben."), 6000)
        if tool == "clone":
            self.statusBar().showMessage(tr("Kopierstempel: Alt oder Umschalt + Klick setzt die Quelle."), 7000)
        elif tool == "crop":
            self.statusBar().showMessage(tr("Rahmen ziehen und Eingabetaste drücken."), 5000)

    def show_options(self, tool):
        groups = (
            (self.paint_widgets, tool in Canvas.tools_brush or tool in Canvas.tools_shape or tool in ("clone", "bucket", "gradient")),
            (self.brush_widgets, tool in Canvas.tools_brush),
            (self.bucket_widgets, tool == "bucket"),
            (self.gradient_widgets, tool == "gradient"),
            (self.select_widgets, tool in Canvas.tools_select),
            (self.view_widgets, tool in VIEW_TOOLS),
        )
        for widgets, visible in groups:
            for action in widgets:
                action.setVisible(visible)

    def sync_preset(self):
        preset = self.canvas.preset
        self.brush_button.setText(f"  {preset.name}  ▾")
        for spin, value in ((self.size_spin, preset.size), (self.opacity_spin, preset.opacity),
                            (self.flow_spin, preset.flow)):
            if spin.value() != value:
                with QSignalBlocker(spin):
                    spin.setValue(value)

    def set_flow(self, value):
        if self.canvas.preset.flow != value:
            self.canvas.preset.flow = value
            self.canvas.presetChanged.emit()

    # ---- Hand, Zoom und Lineale am Bild ----------------------------------------------------

    def eventFilter(self, obj, event):
        if obj is self.canvas:
            kind = event.type()
            if kind in (QEvent.Type.MouseMove, QEvent.Type.Leave):
                QTimer.singleShot(0, self.hruler.update)
                QTimer.singleShot(0, self.vruler.update)
            if self.canvas.tool in VIEW_TOOLS and kind in (
                    QEvent.Type.MouseButtonPress, QEvent.Type.MouseMove, QEvent.Type.MouseButtonRelease,
                    QEvent.Type.MouseButtonDblClick):
                self.view_tool_event(kind, event)
                return True
        return super().eventFilter(obj, event)

    def view_tool_event(self, kind, event):
        hbar, vbar = self.scroll.horizontalScrollBar(), self.scroll.verticalScrollBar()
        if kind == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
            if self.canvas.tool == "hand":
                self._pan = (event.globalPosition(), hbar.value(), vbar.value())
                self.canvas.setCursor(Qt.CursorShape.ClosedHandCursor)
            else:
                out = bool(event.modifiers() & Qt.KeyboardModifier.AltModifier)
                self.zoom_at(event.position() / self.canvas.zoom, .8 if out else 1.25)
        elif kind == QEvent.Type.MouseMove and self._pan is not None:
            start, x, y = self._pan
            delta = event.globalPosition() - start
            hbar.setValue(round(x - delta.x()))
            vbar.setValue(round(y - delta.y()))
        elif kind == QEvent.Type.MouseButtonRelease and self._pan is not None:
            self._pan = None
            self.canvas.setCursor(Qt.CursorShape.OpenHandCursor)

    def zoom_at(self, point, factor):
        """Zoomt so, dass der Bildpunkt unter dem Mauszeiger an seiner Stelle bleibt."""
        viewport = self.scroll.viewport()
        before = self.canvas.mapTo(viewport, (point * self.canvas.zoom).toPoint())
        self.canvas.set_zoom(self.canvas.zoom * factor)

        def keep():
            after = self.canvas.mapTo(viewport, (point * self.canvas.zoom).toPoint())
            hbar, vbar = self.scroll.horizontalScrollBar(), self.scroll.verticalScrollBar()
            hbar.setValue(hbar.value() + after.x() - before.x())
            vbar.setValue(vbar.value() + after.y() - before.y())
        QTimer.singleShot(0, keep)

    def dragEnterEvent(self, event):
        if any(url.toLocalFile().lower().endswith((".abr", ".gbr")) for url in event.mimeData().urls()):
            event.acceptProposedAction()

    def dropEvent(self, event):
        paths = [url.toLocalFile() for url in event.mimeData().urls()
                 if url.toLocalFile().lower().endswith((".abr", ".gbr"))]
        if paths:
            self.brush_panel.import_paths(paths)
            event.acceptProposedAction()

    def selftest(self):
        """Malt mit jedem Pinsel, Werkzeug und importiert eine erzeugte .abr (für den Build)."""
        import tempfile
        from PySide6.QtCore import QPointF
        from . import brushes as B
        from .brushengine import BrushLibrary, Stroke, bucket_fill, gradient_fill
        with tempfile.TemporaryDirectory() as tmp:
            library = BrushLibrary(tmp)
            abr = Path(tmp, "test.abr")
            abr.write_bytes(B.write_test_abr([B.round_tip(40, 30), B.star_tip(30)], 6, [tr("Weich"), tr("Stern")]))
            added = library.import_file(abr)
            assert [p.name for p in added] == ["Weich", "Stern"], added
            image = self.doc.layer.image
            for preset in library.presets:
                for mode in ("paint", "erase", "smudge"):
                    stroke = Stroke(image, preset.copy(size=min(preset.size, 40)), T("#8fb3ff"), library, mode)
                    for i in range(12):
                        stroke.add(QPointF(50 + i * 9, 60 + (i % 3) * 7), .3 + i / 20)
            bucket_fill(image, 5, 5, T("#ff0000"), 40)
            gradient_fill(image, QPointF(0, 0), QPointF(200, 100), T("#00ff00"), "radial", opacity=.5)
            self.brush_panel.library.presets.append(added[0])
            self.brush_panel.populate()
            self.brush_panel.library.presets.remove(added[0])
        for tool, *_ in TOOLS:
            self.select_tool(tool, tool)
        self.select_tool("brush", tr("Pinsel"))
        # Protokoll: zwei Schritte, zurückspringen, wieder vor
        self.add_layer("A")
        self.add_layer("B")
        assert self.history_list.count() == len(self.doc.undo) + 1
        self.go_to_history(len(self.doc.undo) - 2)
        assert len(self.doc.redo) == 2 and self.history_list.count() == len(self.doc.undo) + 3
        self.go_to_history(len(self.doc.undo) + 2)
        assert not self.doc.redo
        self.swap_colors()
        self.reset_colors()
        self.update_previews()
        print("Art: Pinsel-Selbsttest bestanden")

    # ---- Farben ----------------------------------------------------------------------------

    def update_color(self):
        self.toolbox.colors.set_colors(self.canvas.color, self.bg_color)
        self.toolbox.colors.setToolTip(tr("Vordergrund {v0}, Hintergrund {v1} – X tauscht, D setzt Schwarz/Weiß",
                                          v0=self.canvas.color.name(), v1=self.bg_color.name()))
        if hasattr(self, "color_panel"):
            self.color_panel.set_color(self.canvas.color)

    def set_foreground(self, color):
        self.canvas.color = QColor(color)
        self.update_color()

    def set_background(self, color):
        self.bg_color = QColor(color)
        self.update_color()

    def swap_colors(self):
        self.canvas.color, self.bg_color = QColor(self.bg_color), QColor(self.canvas.color)
        self.update_color()

    def reset_colors(self):
        self.canvas.color, self.bg_color = QColor("#000000"), QColor("#ffffff")
        self.update_color()

    def choose_background(self):
        color = QColorDialog.getColor(self.bg_color, self, tr("Hintergrundfarbe"))
        if color.isValid():
            self.set_background(color)

    def go_to_history(self, done):
        self.doc.go_to(done)
        self.canvas.clone_source = None
        self.refresh()

    def ask_feather(self):
        value, ok = QInputDialog.getInt(self, tr("Weiche Auswahlkante"), tr("Radius in Pixeln"),
                                        self.doc.feather, 0, 100)
        if ok:
            self.set_feather(value)
            self.refresh()

    def show_shortcuts(self):
        lines = [f"{label}: {shortcut}" for _key, label, shortcut, _s in TOOLS if shortcut]
        lines += [tr("Farben tauschen: X"), tr("Standardfarben: D"), tr("Lineale: Strg+R"),
                  tr("Einpassen: Strg+0"), tr("Frei transformieren: Strg+T")]
        QMessageBox.information(self, tr("Tastenkürzel"), "\n".join(lines))

    def choose_color(self):
        color = QColorDialog.getColor(self.canvas.color, self, tr("Vordergrundfarbe"))
        if color.isValid():
            self.set_foreground(color)

    def activate_layer(self, row):
        if row >= 0:
            self.doc.active = len(self.doc.layers) - 1 - row
            self.canvas.clone_source = None
            self.refresh()

    def toggle_visibility(self, item):
        layer = self.doc.layers[item.data(Qt.ItemDataRole.UserRole)]
        visible = item.checkState() == Qt.CheckState.Checked
        if layer.visible != visible:
            self.doc.checkpoint(tr("Ebene einblenden") if visible else tr("Ebene ausblenden"))
            layer.visible = visible
            self.refresh()

    def rename_layer(self, item):
        layer = self.doc.layers[item.data(Qt.ItemDataRole.UserRole)]
        name, ok = QInputDialog.getText(self, tr("Ebene umbenennen"), tr("Name"), text=layer.name)
        if ok and name.strip() and name.strip() != layer.name:
            self.doc.checkpoint(tr("Ebene umbenennen"))
            layer.name = name.strip()[:120]
            self.refresh()

    def set_layer_opacity(self, value):
        if self.doc.layer.opacity != value:
            self.doc.checkpoint(tr("Ebenendeckkraft"))
            self.doc.layer.opacity = value
            self.refresh()

    def set_feather(self, value):
        self.doc.feather = value

    def add_mask(self):
        try:
            self.doc.add_mask()
        except HANDLED_ERRORS as error:
            self.error(error)
            return
        self.refresh()

    def remove_mask(self):
        self.doc.remove_mask()
        self.refresh()

    def transform_layer(self):
        if not self.doc.layer.visible:
            return
        try:
            dialog = TransformDialog(self, self.doc)
            if dialog.exec() != QDialog.DialogCode.Accepted or dialog.matrix().isIdentity():
                return
            transformed = self.doc.layer.transformed(dialog.matrix())
        except HANDLED_ERRORS as error:
            self.error(error)
            return
        self.doc.checkpoint(tr("Frei transformieren"))
        self.doc.layers[self.doc.active] = transformed
        self.canvas.clone_source = None
        self.refresh()

    def add_layer(self, name=None, image=None):
        try:
            self.doc.add_layer(name or tr("Ebene {v0}", v0=len(self.doc.layers) + 1), image)
        except HANDLED_ERRORS as exc:
            self.error(exc)
            return
        self.canvas.clone_source = None
        self.refresh()

    def move_layer(self, step):
        current = self.doc.active
        target = current + step
        if 0 <= target < len(self.doc.layers):
            self.doc.checkpoint(tr("Ebene verschieben"))
            self.doc.layers[current], self.doc.layers[target] = self.doc.layers[target], self.doc.layers[current]
            self.doc.active = target
            self.refresh()

    def remove_layer(self):
        if len(self.doc.layers) > 1:
            self.doc.checkpoint(tr("Ebene löschen"))
            self.doc.layers.pop(self.doc.active)
            self.doc.active = min(self.doc.active, len(self.doc.layers) - 1)
            self.canvas.clone_source = None
            self.refresh()

    def history(self, backwards):
        self.doc.step(backwards)
        self.canvas.clone_source = None
        self.refresh()

    def select_all(self):
        selection = QPainterPath()
        selection.addRect(self.doc.layer.image.rect())
        self.doc.selection = selection
        self.refresh()

    def deselect(self):
        self.doc.selection = QPainterPath()
        self.refresh()

    def crop(self):
        if self.doc.crop():
            self.canvas.clone_source = None
            self.fit()
            self.refresh()

    def delete_selection(self):
        if self.doc.clear_selection_pixels():
            self.refresh()

    def fill(self):
        if not self.doc.layer.visible:
            return
        layer = self.doc.layer.image
        if self.doc.selection.isEmpty():
            self.doc.checkpoint(tr("Fläche füllen"))
            with QPainter(layer) as painter:
                painter.fillRect(layer.rect(), self.canvas.color)
        else:
            bounds = self.doc.selection_bounds(feathered=True)
            if bounds.isEmpty():
                return
            color = transparent(bounds.size())
            color.fill(self.canvas.color)
            apply_alpha(color, self.doc.selection_mask(bounds))
            self.doc.checkpoint(tr("Fläche füllen"))
            with QPainter(layer) as painter:
                painter.drawImage(bounds.topLeft(), color)
        self.refresh()

    def copy(self):
        QApplication.clipboard().setImage(self.doc.render(self.doc.selection_bounds(feathered=True), selection=True))

    def cut(self):
        bounds = self.doc.selection_bounds(feathered=True)
        if bounds.isEmpty():
            return
        image = self.doc.layer.rendered().copy(bounds)
        apply_alpha(image, self.doc.selection_mask(bounds))
        QApplication.clipboard().setImage(image)
        self.delete_selection()

    def paste(self):
        image = QApplication.clipboard().image()
        if not image.isNull():
            self.add_layer(tr("Zwischenablage"), image)

    def fit(self):
        area = self.scroll.viewport().size()
        size = self.doc.size
        self.canvas.set_zoom(min(1, (area.width() - 40) / size.width(),
                                 (area.height() - 40) / size.height()))

    def error(self, exc):
        QMessageBox.warning(self, "Art", str(exc))

    def confirm_discard(self):
        if not self.doc.modified:
            return True
        buttons = QMessageBox.StandardButton
        choice = QMessageBox.question(self, tr("Änderungen speichern?"), tr("Das Projekt enthält ungespeicherte Änderungen."),
                                      buttons.Save | buttons.Discard | buttons.Cancel, buttons.Save)
        return choice == buttons.Discard or (choice == buttons.Save and self.save())

    def set_document(self, document, path=None, source_name=""):
        self.path = path
        self.source_name = source_name
        self.canvas.set_document(document)
        document.label_hint = self.tool_label
        self.fit()
        self.refresh()

    def new(self):
        dialog = QDialog(self)
        dialog.setWindowTitle(tr("Neues transparentes Bild"))
        form = QFormLayout(dialog)
        dimensions = []
        for name, default in ((tr("Breite"), 1000), (tr("Höhe"), 700)):
            spin = QSpinBox()
            spin.setRange(1, MAX_SIDE)
            spin.setValue(default)
            spin.setSuffix(" px")
            form.addRow(name, spin)
            dimensions.append(spin)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        form.addRow(buttons)
        if dialog.exec() and self.confirm_discard():
            try:
                size = QSize(*(spin.value() for spin in dimensions))
                check_size(size)
                self.set_document(Document(transparent(size)))
            except HANDLED_ERRORS as exc:
                self.error(exc)

    def open(self):
        name, _ = QFileDialog.getOpenFileName(self, tr("Bild oder Projekt öffnen"), "", f"{PROJECT};;{IMAGES}")
        if name and self.confirm_discard():
            self.open_path(Path(name))

    def open_path(self, path):
        try:
            is_project = path.suffix.lower() == ".cart"
            if is_project:
                document = Document.open_project(path)
            else:
                document = Document(read_image(QImageReader(str(path))), path.stem)
            self.set_document(document, path if is_project else None, path.name)
        except HANDLED_ERRORS as exc:
            self.error(exc)

    def import_layer(self):
        name, _ = QFileDialog.getOpenFileName(self, tr("Bild als Ebene öffnen"), "", IMAGES)
        if name:
            try:
                self.add_layer(Path(name).stem, read_image(QImageReader(name)))
            except HANDLED_ERRORS as exc:
                self.error(exc)

    def output_path(self, caption, suffix, file_filter):
        suggested = Path(self.source_name or "Unbenannt").with_suffix(suffix)
        name, _ = QFileDialog.getSaveFileName(self, caption, str(suggested), file_filter)
        if not name:
            return None
        path = Path(name)
        if path.suffix.lower() != suffix:
            path = path.with_name(path.name + suffix)
            if path.exists() and QMessageBox.question(
                self, "Datei ersetzen?", f"„{path.name}“ existiert bereits. Ersetzen?"
            ) != QMessageBox.StandardButton.Yes:
                return None
        return path

    def save_as(self):
        path = self.output_path(tr("Projekt speichern"), ".cart", PROJECT)
        return self.save_project(path) if path else False

    def save(self):
        return self.save_project(self.path) if self.path else self.save_as()

    def save_project(self, path):
        try:
            self.doc.save_project(path)
        except HANDLED_ERRORS as exc:
            self.error(exc)
            return False
        self.path = path
        self.source_name = path.name
        self.refresh()
        return True

    def export(self):
        path = self.output_path(tr("PNG mit Transparenz exportieren"), ".png", "PNG (*.png)")
        if path:
            try:
                self.doc.export_png(path)
            except HANDLED_ERRORS as exc:
                self.error(exc)
            else:
                self.statusBar().showMessage(tr("PNG gespeichert."), 4000)

    def closeEvent(self, event):
        event.setAccepted(self.confirm_discard())


def main():
    args = sys.argv[1:]
    app = QApplication(sys.argv[:1])
    app.setApplicationName("Creative Art")
    app.setDesktopFileName("creative-art")
    app.setWindowIcon(QIcon.fromTheme("creative-art"))
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    palette = app.palette()
    for role, color in {
        QPalette.ColorRole.Window: T("#1c2029"),
        QPalette.ColorRole.WindowText: T("#dce6ff"),
        QPalette.ColorRole.Base: T("#12151b"),
        QPalette.ColorRole.AlternateBase: T("#232836"),
        QPalette.ColorRole.Text: T("#dce6ff"),
        QPalette.ColorRole.Button: T("#232836"),
        QPalette.ColorRole.ButtonText: T("#dce6ff"),
        QPalette.ColorRole.Highlight: T("#8fb3ff"),
        QPalette.ColorRole.HighlightedText: T("#12151b"),
    }.items():
        palette.setColor(role, QColor(color))
    app.setPalette(palette)
    window = Window()
    window.show()
    if args == ["--selftest"]:
        app.processEvents()
        window.selftest()
        app.processEvents()
        return 0
    if args:
        window.open_path(Path(args[0]))
    else:
        QTimer.singleShot(0, window.fit)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
