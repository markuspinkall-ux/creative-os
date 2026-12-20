"""Widgets: auswählen, welche Widgets auf dem Schreibtisch sind (wie Systemsteuerung › Apps), und
Widgets aus dem Katalog installieren. Auf welchem Monitor ein Widget sitzt, legt man fest, indem man es
dorthin zieht – das wird gespeichert; eine eigene Monitor-Auswahl gibt es deshalb nicht mehr."""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

import json
import sys
import threading

from pathlib import Path

from PySide6.QtCore import QSignalBlocker, QSize, QTimer, Qt, Signal
from PySide6.QtDBus import QDBusConnection, QDBusInterface, QDBusMessage
from PySide6.QtGui import QColor, QIcon, QPalette
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QFrame, QHBoxLayout, QLabel, QMainWindow,
    QPlainTextEdit, QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

from .dbus_service import PATH, SERVICE

from .widget_extras import CLOCK_URL, clock_descriptor, read_small

try:  # Design (Graphit/Porzellan) und Akzentfarbe von Gibeon OS
    from creative_look import install as _look_install, themed as T
    _look_install()
except ImportError:
    def T(value):
        return value



ICONS = Path(__file__).resolve().parent / "qml" / "Creative" / "icons-light"

# key, Name, Beschreibung, Symbol, Kachelfarbe (Pastell wie die Widget-Köpfe)
WIDGETS = (
    ("shelf", tr("Ablage"), tr("Apps, Ordner und Dateien griffbereit oben auf dem Schreibtisch"), "pin", "#dfe3ff"),
    ("stats", tr("Leistungsanzeige"), tr("Prozessor, Grafikkarte, Speicher und Temperaturen"), "chart", "#d8f0ea"),
    ("rss", tr("RSS-Nachrichten"), tr("Schlagzeilen aus deinen Lieblingsquellen"), "rss", "#ffe3d2"),
    ("weather", tr("Wetter mit Regenradar"), tr("Vorhersage für deinen Ort und Regenradar"), "cloud", "#d6ecfb"),
    ("kalender", tr("Kalender"), tr("Monatsübersicht mit Terminen"), "calendar", "#e7dcff"),
    ("boerse", tr("Börse"), tr("Kurse deiner Aktien und Indizes"), "chart", "#dff3d8"),
    ("kino", tr("Kino"), tr("Aktuelle Kinofilme und Filmsuche mit Bewertungen (TMDB)"), "video", "#ffdfe6"),
    ("clock", tr("Analoge Uhr"), tr("Uhr mit Stunden-, Minuten- und Sekundenzeiger"), "clock", "#fde8c8"),
    ("notes", tr("Notizen"), tr("Notizzettel zum Reintippen – wird automatisch gespeichert"), "notes", "#fff1b8"),
    ("akku", tr("Akku"), tr("Für Laptops: Ladestand auf dem Schreibtisch und in der Taskleiste"), "battery", "#d8f0ea"),
    ("twitch", tr("Twitch-Favoriten"), tr("Wer von deinen Kanälen gerade live ist"), "twitch", "#e5dbff"),
    ("miniplayer", tr("Mini-Player"), tr("YouTube und Twitch in einem kleinen Fenster"), "player", "#ffd9e0"),
    ("ki", tr("KI-Helfer"), tr("Lokale KI zum Fragen – Open Source, ohne Internet"), "sparkle", "#e7dcff"),
    ("uebersetzer", tr("Übersetzer"), tr("Offline übersetzen, weitere Sprachen ladbar"), "translate", "#d6ecfb"),
    ("viz", tr("Musik-Visualizer"), tr("Bewegte Balken zur Musik hinter der Taskleiste"), "music", "#ffe3d2"),
)
# Diese kommen aus dem Widget-Katalog und werden erst installiert
CATALOG = {"clock", "notes", "akku"}

STYLE = """
    QMainWindow, QWidget#page { background:#12151b; }
    QLabel { color:#dce6ff; background:transparent; }
    QLabel#title { font-size:24px; font-weight:700; }
    QLabel#muted, QLabel#desc { color:rgba(220,230,255,0.6); }
    QLabel#desc { font-size:11px; }
    QLabel#name { font-size:14px; }
    QLabel#cardTitle { font-size:14px; font-weight:700; }
    QFrame#card { background:#1c2029; border-radius:16px; }
    QFrame#line { background:rgba(255,255,255,0.08); max-height:1px; min-height:1px; border:none; }
    QFrame#tile { border-radius:10px; }
    QCheckBox#switch { spacing:0; }
    QCheckBox#switch::indicator { width:52px; height:28px; border-radius:14px; }
    QCheckBox#switch::indicator:unchecked { image:url(%(off)s); }
    QCheckBox#switch::indicator:checked { image:url(%(on)s); }
    QCheckBox#switch::indicator:disabled { image:url(%(dis)s); }
    QPushButton { background:rgba(255,255,255,0.08); color:#dce6ff; border:none; border-radius:10px;
        padding:7px 14px; font-weight:700; }
    QPushButton:hover { background:rgba(255,255,255,0.13); }
    QPushButton#primary { background:#8fb3ff; color:#12151b; }
    QPushButton#link { background:transparent; color:#8fb3ff; padding:4px 6px; font-weight:400; }
    QPushButton:disabled { color:rgba(220,230,255,0.35); }
    QPlainTextEdit { background:#12151b; color:#dce6ff; border:1px solid rgba(255,255,255,0.08);
        border-radius:10px; padding:6px; }
    QScrollArea { border:none; background:transparent; }
"""


def _switch_images():
    """Schieberegler wie in Systemsteuerung › Apps als kleine SVGs (Qt-Stylesheets können keine Knöpfe zeichnen)."""
    import tempfile
    folder = Path(tempfile.gettempdir()) / f"gibeon-widgets-{QApplication.applicationPid()}"
    folder.mkdir(exist_ok=True)
    accent = T("#8fb3ff")
    try:
        from creative_look import is_light
        light = is_light()
    except ImportError:
        light = False
    track, hair = ("#dfe2ee", "#cfd3e3") if light else ("#2a3040", "#3a4252")

    def svg(name, on, alpha=1.0):
        bg, border = (accent, accent) if on else (track, hair)
        knob = 29 if on else 3
        dot = f'<circle cx="{knob + 11}" cy="14" r="4" fill="{accent}"/>' if on else ""
        (folder / name).write_text(
            f'<svg xmlns="http://www.w3.org/2000/svg" width="52" height="28" opacity="{alpha}">'
            f'<rect x="0.5" y="0.5" width="51" height="27" rx="13.5" fill="{bg}" stroke="{border}"/>'
            f'<circle cx="{knob + 11}" cy="14" r="11" fill="#ffffff" stroke="rgba(0,0,0,0.12)"/>{dot}</svg>')
        return str(folder / name)
    return {"on": svg("an.svg", True), "off": svg("aus.svg", False), "dis": svg("gesperrt.svg", False, 0.45)}


class WidgetWindow(QMainWindow):
    downloaded = Signal(str, str)

    def __init__(self, check=False):
        super().__init__()
        self.setWindowTitle("Widgets")
        self.resize(720, 820)
        self.setStyleSheet(STYLE % _switch_images())
        self.bus = QDBusInterface(SERVICE, PATH, SERVICE, QDBusConnection.sessionBus())
        self.bus.setTimeout(1200)
        self.loading = False
        self.installed = False
        self.notes_installed = False
        self.akku_installed = False
        self.available = False
        self.last_channels = None
        self.switches = {}
        self.install_buttons = {}
        self.remove_buttons = {}
        self.downloaded.connect(self.finish_download)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self.setCentralWidget(scroll)
        page = QWidget(objectName="page")
        scroll.setWidget(page)
        layout = QVBoxLayout(page)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(16)
        layout.addWidget(QLabel("Widgets", objectName="title"))
        hinweis = tr("Wähle aus, welche Widgets auf dem Schreibtisch sind. Auf einen anderen Monitor kommt ein Widget, indem du es einfach dorthin ziehst.")
        sub = QLabel(hinweis, objectName="muted")
        sub.setWordWrap(True)
        layout.addWidget(sub)

        card, box = self.card(layout, tr("Auf dem Schreibtisch"), tr("Schieberegler an = das Widget ist zu sehen"))
        for i, (key, name, desc, icon, color) in enumerate(WIDGETS):
            if i:
                box.addWidget(QFrame(objectName="line"))
            box.addWidget(self.widget_row(key, name, desc, icon, color))

        twitch_card, twitch = self.card(layout, tr("Twitch-Favoriten"),
                                        tr("Bis zu acht Benutzernamen oder Kanal-Links, je einer pro Zeile."))
        self.channels = QPlainTextEdit()
        self.channels.setPlaceholderText("riotgames\nhttps://www.twitch.tv/monstercat")
        self.channels.setFixedHeight(84)
        self.channels.setAccessibleName(tr("Twitch-Kanäle"))
        twitch.addWidget(self.channels)
        row = QHBoxLayout()
        note = QLabel(tr("Für den Live-Status fragt das Widget die Kanalnamen bei DecAPI ab."), objectName="desc")
        note.setWordWrap(True)
        row.addWidget(note, 1)
        self.save_button = QPushButton(tr("Kanäle speichern"))
        self.save_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_button.clicked.connect(self.save_channels)
        row.addWidget(self.save_button)
        twitch.addLayout(row)

        self.message = QLabel(objectName="muted")
        self.message.setWordWrap(True)
        layout.addWidget(self.message)
        layout.addStretch()
        if not check:
            self.refresh()
            timer = QTimer(self)
            timer.timeout.connect(self.refresh)
            timer.start(2000)

    def card(self, parent, heading, subtitle=""):
        card = QFrame(objectName="card")
        box = QVBoxLayout(card)
        box.setContentsMargins(18, 16, 18, 12)
        box.setSpacing(4)
        box.addWidget(QLabel(heading, objectName="cardTitle"))
        if subtitle:
            sub = QLabel(subtitle, objectName="desc")
            sub.setWordWrap(True)
            box.addWidget(sub)
            box.addSpacing(6)
        parent.addWidget(card)
        return card, box

    def widget_row(self, key, name, desc, icon, color):
        row = QWidget()
        row.setFixedHeight(58)
        lay = QHBoxLayout(row)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(14)
        tile = QFrame(objectName="tile")
        tile.setFixedSize(36, 36)
        tile.setStyleSheet(f"QFrame#tile {{ background:{color}; border-radius:10px; }}")
        tl = QHBoxLayout(tile)
        tl.setContentsMargins(0, 0, 0, 0)
        pic = QLabel()
        svg = ICONS / f"{icon}.svg"
        if svg.is_file():
            pic.setPixmap(QIcon(str(svg)).pixmap(QSize(20, 20)))
        pic.setAlignment(Qt.AlignmentFlag.AlignCenter)
        tl.addWidget(pic)
        lay.addWidget(tile)
        text = QVBoxLayout()
        text.setSpacing(1)
        text.addStretch()
        text.addWidget(QLabel(name, objectName="name"))
        d = QLabel(desc, objectName="desc")
        text.addWidget(d)
        text.addStretch()
        lay.addLayout(text, 1)
        if key in CATALOG:
            remove = QPushButton(tr("Entfernen"), objectName="link")
            remove.setCursor(Qt.CursorShape.PointingHandCursor)
            remove.clicked.connect(lambda _=False, k=key: self.toggle_catalog(k))
            lay.addWidget(remove)
            self.remove_buttons[key] = remove
            install = QPushButton(tr("Installieren"), objectName="primary")
            install.setCursor(Qt.CursorShape.PointingHandCursor)
            install.clicked.connect(lambda _=False, k=key: self.toggle_catalog(k))
            lay.addWidget(install)
            self.install_buttons[key] = install
        switch = QCheckBox(objectName="switch")
        switch.setCursor(Qt.CursorShape.PointingHandCursor)
        switch.setAccessibleName(name)
        switch.toggled.connect(lambda enabled, k=key: self.set_enabled(k, enabled))
        lay.addWidget(switch)
        self.switches[key] = switch
        return row

    def call(self, method, *args):
        if not self.bus.isValid():
            self.bus = QDBusInterface(SERVICE, PATH, SERVICE, QDBusConnection.sessionBus())
            self.bus.setTimeout(1200)
        reply = self.bus.call(method, *args)
        if reply.type() == QDBusMessage.MessageType.ErrorMessage or not reply.arguments():
            raise ValueError(tr("Die Gibeon-Shell ist gerade nicht erreichbar."))
        return reply.arguments()[0]

    def refresh(self):
        try:
            state = json.loads(self.call("widgetState"))
        except ValueError as exc:
            if self.available or not self.message.text():
                self.message.setText(str(exc))
            self.available = False
            state = {}
        else:
            if not self.available:
                self.message.clear()
            self.available = True
        self.installed = state.get("clockInstalled", False)
        self.notes_installed = state.get("notesInstalled", False)
        self.akku_installed = state.get("akkuInstalled", False)
        installed = {"clock": self.installed, "notes": self.notes_installed, "akku": self.akku_installed}
        for name, switch in self.switches.items():
            ready = installed.get(name, True)
            switch.setVisible(ready)
            switch.setEnabled(self.available and ready)
            if self.available:
                with QSignalBlocker(switch):
                    switch.setChecked(bool(state.get(name, False)))
        if self.available:
            channels = "\n".join(state["channels"])
            current = self.channels.toPlainText()
            if current != channels and (self.last_channels is None or current == self.last_channels):
                self.channels.setPlainText(channels)
            self.last_channels = channels
        self.save_button.setEnabled(self.available)
        self.update_download_button()

    def set_enabled(self, name, enabled):
        self.apply("setWidgetEnabled", name, enabled)

    def save_channels(self):
        if self.apply("setTwitchChannels", self.channels.toPlainText()):
            self.last_channels = None
            self.refresh()
            self.message.setText(tr("Twitch-Kanäle gespeichert."))

    def apply(self, method, *args):
        try:
            error = self.call(method, *args)
        except ValueError as exc:
            error = str(exc)
        self.refresh()
        if error:
            self.message.setText(error)
        return not error

    def update_download_button(self):
        installed = {"clock": self.installed, "notes": self.notes_installed, "akku": self.akku_installed}
        for key, install in self.install_buttons.items():
            done = installed[key]
            install.setVisible(not done)
            install.setEnabled(self.available and not (key == "clock" and self.loading))
            install.setText(tr("Lädt …") if key == "clock" and self.loading
                            else tr("Herunterladen") if key == "clock" else tr("Installieren"))
            self.remove_buttons[key].setVisible(done)
            self.remove_buttons[key].setEnabled(self.available)

    def toggle_catalog(self, key):
        {"clock": self.toggle_clock, "notes": self.toggle_notes, "akku": self.toggle_akku}[key]()

    def toggle_clock(self):
        if not self.installed:
            self.download_clock()
        elif self.apply("removeClockWidget"):
            self.message.setText(tr("Die analoge Uhr wurde entfernt. Über „Herunterladen“ kommt sie jederzeit wieder."))

    def toggle_akku(self):
        install = not self.akku_installed
        if self.apply("installAkkuWidget", install):
            self.message.setText(
                tr("Das Akku-Widget wurde installiert: Ladestand auf dem Schreibtisch und in der Taskleiste. Auf PCs ohne Akku bleibt es unsichtbar.") if install else tr("Das Akku-Widget wurde entfernt."))

    def toggle_notes(self):
        install = not self.notes_installed
        if self.apply("installNotesWidget", install):
            self.message.setText(
                tr("Die Notizen wurden installiert und auf dem Desktop aktiviert. Einfach hineinklicken und tippen.")
                if install else
                tr("Das Notizen-Widget wurde entfernt. Der Text bleibt gespeichert und ist beim erneuten Installieren wieder da."))

    def download_clock(self):
        self.loading = True
        self.update_download_button()

        def work():
            try:
                raw = read_small(CLOCK_URL)
                clock_descriptor(raw)
            except (OSError, ValueError) as exc:
                self.downloaded.emit("", str(exc))
            else:
                self.downloaded.emit(raw, "")

        threading.Thread(target=work, daemon=True).start()

    def finish_download(self, raw, error):
        self.loading = False
        self.update_download_button()
        if error:
            self.message.setText(tr("Download fehlgeschlagen. ") + error)
        elif self.apply("installClockWidget", raw):
            self.message.setText(tr("Die analoge Uhr wurde installiert und auf dem Desktop aktiviert."))


def main():
    app = QApplication(sys.argv[:1])
    app.setApplicationName("Creative Widgets")
    app.setDesktopFileName("creative-widgets")
    app.setWindowIcon(QIcon.fromTheme("creative-widgets"))
    app.setStyle("Fusion")
    palette = app.palette()
    for role, color in {
        QPalette.ColorRole.Window: T("#161922"), QPalette.ColorRole.WindowText: T("#dce6ff"),
        QPalette.ColorRole.Base: T("#131722"), QPalette.ColorRole.Text: T("#dce6ff"),
        QPalette.ColorRole.Button: T("#293246"), QPalette.ColorRole.ButtonText: T("#dce6ff"),
        QPalette.ColorRole.Highlight: T("#84a9f7"), QPalette.ColorRole.HighlightedText: T("#111827"),
    }.items():
        palette.setColor(role, QColor(color))
    app.setPalette(palette)
    check = "--selftest" in sys.argv[1:]
    window = WidgetWindow(check)
    window.show()
    if check:
        app.processEvents()
        return 0
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
