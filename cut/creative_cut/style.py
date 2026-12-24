"""Aussehen von Cut. Werte sind Graphit-Farben; creative_look übersetzt sie ins gewählte Design
(Porzellan) und in die Akzentfarbe von Gibeon OS."""
try:
    from creative_look import install as _look_install, themed as T
    _look_install()
except ImportError:
    def T(value):
        return value

from PySide6.QtGui import QColor, QIcon, QPixmap

STYLE = """
QWidget { font-family: "Inter", "Arial"; font-size: 12px; color: #dce6ff; }
QMainWindow, QWidget#root { background: #12151b; }
QWidget#header { background: #1c2029; border-bottom: 1px solid #2a303d; }
QMenuBar { background: transparent; border: none; }
QMenuBar::item { padding: 6px 9px; border-radius: 6px; background: transparent; }
QMenuBar::item:selected { background: #232836; }
QMenu { background: #1c2029; border: 1px solid #2a303d; padding: 5px; border-radius: 8px; }
QMenu::item { padding: 6px 28px 6px 16px; border-radius: 5px; }
QMenu::item:selected { background: #8fb3ff; color: #12151b; }
QMenu::item:disabled { color: #6f7a92; }
QMenu::separator { height: 1px; background: #2a303d; margin: 4px 8px; }
QFrame#panel { background: #1c2029; border: 1px solid #2a303d; border-radius: 10px; }
QLabel#panelTitle { font-weight: bold; font-size: 12px; }
QLabel#muted, QLabel#hint { color: #9aa6c4; }
QLabel#section { color: #9aa6c4; font-size: 10px; font-weight: bold; letter-spacing: 1px; }
QLabel#timecode { font-family: "JetBrains Mono", "DejaVu Sans Mono", monospace; color: #8fb3ff; font-size: 13px; }
QLabel#bigTimecode { font-family: "JetBrains Mono", "DejaVu Sans Mono", monospace; color: #8fb3ff; font-size: 16px; font-weight: 600; }
QPushButton { background: #232836; border: 1px solid #2a303d; border-radius: 8px; padding: 6px 12px; }
QPushButton:hover { background: #2a3040; }
QPushButton:checked { background: #2a3a5c; border-color: #8fb3ff; color: #8fb3ff; }
QPushButton#primary { background: #8fb3ff; color: #12151b; border: none; font-weight: bold; padding: 7px 16px; }
QPushButton#primary:hover { background: #a6c3ff; }
QPushButton#danger { color: #ff8a8e; }
QToolButton { background: transparent; border: 1px solid transparent; border-radius: 7px; padding: 4px; }
QToolButton:hover { background: #232836; }
QToolButton:checked { background: #2a3a5c; border-color: #8fb3ff; }
QToolButton#play { background: #8fb3ff; border-radius: 16px; }
QToolButton#play:hover { background: #a6c3ff; }
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QPlainTextEdit {
    background: #12151b; border: 1px solid #2a303d; border-radius: 6px; padding: 4px 7px; selection-background-color: #8fb3ff; }
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QPlainTextEdit:focus { border-color: #8fb3ff; }
QComboBox::drop-down { border: none; width: 18px; }
QComboBox QAbstractItemView { background: #1c2029; border: 1px solid #2a303d; selection-background-color: #2a3a5c; }
QTabBar::tab { background: transparent; color: #9aa6c4; padding: 7px 11px; border: none; border-bottom: 2px solid transparent; }
QTabBar::tab:selected { color: #dce6ff; font-weight: bold; border-bottom-color: #8fb3ff; }
QTabWidget::pane { border: none; }
QListWidget, QTreeWidget { background: transparent; border: none; outline: none; }
QListWidget::item { border-radius: 8px; padding: 4px; }
QListWidget::item:selected, QTreeWidget::item:selected { background: #2a3a5c; color: #dce6ff; }
QListWidget::item:hover, QTreeWidget::item:hover { background: #232836; }
QTreeWidget::item { padding: 5px 2px; border-radius: 6px; }
QSlider::groove:horizontal { height: 4px; background: #2a303d; border-radius: 2px; }
QSlider::sub-page:horizontal { background: #8fb3ff; border-radius: 2px; }
QSlider::handle:horizontal { width: 14px; height: 14px; margin: -5px 0; border-radius: 7px; background: #8fb3ff; border: 2px solid #1c2029; }
QCheckBox::indicator { width: 16px; height: 16px; border-radius: 4px; border: 1px solid #3a4252; background: #12151b; }
QCheckBox::indicator:checked { background: #8fb3ff; border-color: #8fb3ff; }
QGroupBox { border: 1px solid #2a303d; border-radius: 9px; margin-top: 14px; padding: 10px 8px 8px 8px; font-weight: bold; }
QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; color: #9aa6c4; }
QSplitter::handle { background: transparent; }
QSplitter::handle:hover { background: #2a3a5c; }
QProgressBar { background: #12151b; border: 1px solid #2a303d; border-radius: 6px; text-align: center; height: 16px; }
QProgressBar::chunk { background: #8fb3ff; border-radius: 5px; }
QScrollArea { background: transparent; border: none; }
QScrollArea > QWidget > QWidget { background: transparent; }
QToolTip { background: #1c2029; color: #dce6ff; border: 1px solid #2a303d; padding: 5px; border-radius: 6px; }
"""

# Clipfarben in der Zeitleiste (in beiden Designs kräftig, Text weiß)
CLIP_VIDEO = "#4f5be3"
CLIP_AUDIO = "#2fa36b"
CLIP_TITLE = "#8b6cf0"
CLIP_IMAGE = "#d9773a"


def color(value):
    return QColor(T(value))


def icon(shape, size=18, stroke="#dce6ff", width=1.8, fill="none"):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 24 24">'
           f'<g fill="{fill}" stroke="{stroke}" stroke-width="{width}" stroke-linejoin="round" '
           f'stroke-linecap="round">{shape}</g></svg>')
    pm = QPixmap()
    pm.loadFromData(T(svg).encode(), "SVG")
    return QIcon(pm)


ICONS = {
    "select": '<path d="M6 3l12 9-6 1-3 6z"/>',
    "razor": '<circle cx="6" cy="6" r="3"/><circle cx="6" cy="18" r="3"/><path d="M20 4 8.1 15.9M14.5 14.5 20 20M8.1 8.1 12 12"/>',
    "slip": '<rect x="4" y="7" width="16" height="10" rx="2"/><path d="M9 12h6m-2-2 2 2-2 2"/>',
    "ripple": '<path d="M4 12h16M8 8l-4 4 4 4M16 8l4 4-4 4"/>',
    "magnet": '<path d="M6 4v7a6 6 0 0 0 12 0V4h-4v7a2 2 0 0 1-4 0V4z"/>',
    "play": '<path d="M7 4l13 8-13 8z"/>',
    "pause": '<path d="M7 4h4v16H7zM14 4h4v16h-4z"/>',
    "start": '<path d="M6 5v14M19 5l-10 7 10 7z"/>',
    "end": '<path d="M18 5v14M5 5l10 7-10 7z"/>',
    "prev": '<path d="M15 5l-8 7 8 7z"/>',
    "next": '<path d="M9 5l8 7-8 7z"/>',
    "in": '<path d="M8 4v16M8 12h10m-4-4 4 4-4 4"/>',
    "out": '<path d="M16 4v16M16 12H6m4-4-4 4 4 4"/>',
    "fullscreen": '<path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/>',
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "eye": '<path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
    "eye-off": '<path d="M3 3l18 18M10.6 5.1A10 10 0 0 1 12 5c6 0 10 7 10 7a17 17 0 0 1-3 3.6M6.6 6.6C3.8 8.4 2 12 2 12s4 7 10 7c1.6 0 3-.4 4.3-1"/>',
    "speaker": '<path d="M4 9h4l5-4v14l-5-4H4zM16 9a4 4 0 0 1 0 6"/>',
    "mute": '<path d="M4 9h4l5-4v14l-5-4H4zM17 9l5 6M22 9l-5 6"/>',
    "lock": '<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
    "unlock": '<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 7.5-2"/>',
    "trash": '<path d="M4 7h16M9 7V4h6v3m-8 0 1 13h8l1-13"/>',
    "key": '<path d="M12 3l9 9-9 9-9-9z"/>',
    "up": '<path d="M12 19V5m-6 6 6-6 6 6"/>',
    "down": '<path d="M12 5v14m-6-6 6 6 6-6"/>',
    "search": '<circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/>',
    "film": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 4v16M17 4v16M3 9h4M3 15h4M17 9h4M17 15h4"/>',
    "music": '<path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/>',
    "image": '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 16 5-5 4 4 3-3 6 6"/>',
    "title": '<path d="M5 5h14M12 5v15"/>',
    "fx": '<path d="M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5 18 18M6 18l2.5-2.5M15.5 8.5 18 6"/>',
    "transition": '<rect x="3" y="6" width="8" height="12" rx="1"/><rect x="13" y="6" width="8" height="12" rx="1"/><path d="M9 12h6"/>',
    "export": '<path d="M12 3v12m-5-5 5 5 5-5M5 21h14"/>',
    "undo": '<path d="M9 14 4 9l5-5M4 9h11a5 5 0 0 1 0 10h-3"/>',
    "redo": '<path d="m15 14 5-5-5-5M20 9H9a5 5 0 0 0 0 10h3"/>',
    "zoomin": '<circle cx="11" cy="11" r="7"/><path d="m20 20-4-4M8 11h6M11 8v6"/>',
    "zoomout": '<circle cx="11" cy="11" r="7"/><path d="m20 20-4-4M8 11h6"/>',
    "marker": '<path d="M6 3h12v13l-6 5-6-5z"/>',
}
