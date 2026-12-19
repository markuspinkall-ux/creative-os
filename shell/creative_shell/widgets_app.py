"""Widgets desktop settings and curated widget downloads."""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

import json
import sys
import threading

from PySide6.QtCore import QSignalBlocker, QTimer, Qt, Signal
from PySide6.QtDBus import QDBusConnection, QDBusInterface, QDBusMessage
from PySide6.QtGui import QColor, QFont, QIcon, QPalette
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QFrame, QHBoxLayout, QLabel, QMainWindow,
    QPlainTextEdit, QPushButton, QVBoxLayout, QWidget,
)

from .dbus_service import PATH, SERVICE

# Gehört zur Taskleiste, nicht zu einem Platz auf dem Schreibtisch – keine Monitorwahl
NO_MONITOR = {"viz", "miniplayer"}       # Mini-Player: eigenes Fenster, frei verschiebbar
from .widget_extras import CLOCK_URL, clock_descriptor, read_small

try:  # Design (Graphit/Porzellan) und Akzentfarbe von Gibeon OS
    from creative_look import install as _look_install, themed as T
    _look_install()
except ImportError:
    def T(value):
        return value



class WidgetWindow(QMainWindow):
    downloaded = Signal(str, str)

    def __init__(self, check=False):
        super().__init__()
        self.setWindowTitle("Widgets")
        self.resize(640, 760)
        self.bus = QDBusInterface(SERVICE, PATH, SERVICE, QDBusConnection.sessionBus())
        self.bus.setTimeout(1200)
        self.loading = False
        self.installed = False
        self.available = False
        self.last_channels = None
        self.switches = {}
        self.monitors = {}
        self.monitor_options = {}
        self.downloaded.connect(self.finish_download)
        page = QWidget()
        self.setCentralWidget(page)
        layout = QVBoxLayout(page)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(10)
        title = QLabel("Widgets")
        title.setFont(QFont("Sans Serif", 22, QFont.Weight.DemiBold))
        layout.addWidget(title)
        layout.addWidget(QLabel(tr("Desktop-Widgets verwalten und neue Widgets hinzufügen.")))

        desktop = self.section(layout, tr("Auf dem Desktop"))
        for name, label in (
            ("shelf", tr("Ablage")), ("stats", tr("Leistungsanzeige")), ("rss", "RSS-Nachrichten"),
            ("weather", tr("Wetter mit Regenradar")), ("kalender", tr("Kalender")), ("boerse", tr("Börse")),
            ("clock", tr("Analoge Uhr")), ("notes", tr("Notizen")),
            ("akku", tr("Akku (nur bei Laptops sichtbar)")),
            ("twitch", tr("Twitch-Favoriten")),
            ("miniplayer", tr("Mini-Player (YouTube, Twitch)")),
            ("ki", tr("KI-Helfer (lokale KI, Open Source)")), ("uebersetzer", tr("Übersetzer (offline, weitere Sprachen ladbar)")), ("viz", tr("Musik-Visualizer (hinter der Taskleiste)")),
        ):
            switch = QCheckBox(label)
            switch.toggled.connect(lambda enabled, key=name: self.set_enabled(key, enabled))
            row = QHBoxLayout()
            row.addWidget(switch, 1)
            monitor = QComboBox()
            monitor.setAccessibleName(tr("Zielmonitor für {label}", label=label))
            monitor.setMinimumWidth(190)
            monitor.activated.connect(lambda index, key=name, combo=monitor:
                                      self.apply("setWidgetMonitor", key, combo.itemData(index)))
            row.addWidget(monitor)
            monitor.setVisible(name not in NO_MONITOR)
            desktop.addLayout(row)
            self.switches[name] = switch
            self.monitors[name] = monitor

        twitch = self.section(layout, tr("Twitch-Favoriten"))
        twitch.addWidget(QLabel(tr("Bis zu acht Benutzernamen oder Kanal-Links, je einer pro Zeile.")))
        self.channels = QPlainTextEdit()
        self.channels.setPlaceholderText("riotgames\nhttps://www.twitch.tv/monstercat")
        self.channels.setFixedHeight(76)
        self.channels.setAccessibleName(tr("Twitch-Kanäle"))
        twitch.addWidget(self.channels)
        note = QLabel(tr("Für den Live-Status fragt das Widget die Kanalnamen bei DecAPI ab."))
        note.setWordWrap(True)
        twitch.addWidget(note)
        self.save_button = QPushButton(tr("Kanäle speichern"))
        self.save_button.clicked.connect(self.save_channels)
        twitch.addWidget(self.save_button, alignment=Qt.AlignmentFlag.AlignRight)

        catalog = self.section(layout, tr("Widget-Katalog"))
        row = QHBoxLayout()
        detail = QVBoxLayout()
        detail.addWidget(QLabel(tr("Analoge Uhr")))
        detail.addWidget(QLabel(tr("Uhr mit Stunden-, Minuten- und Sekundenzeiger")))
        row.addLayout(detail, 1)
        self.download_button = QPushButton(tr("Herunterladen"))
        self.download_button.clicked.connect(self.toggle_clock)
        row.addWidget(self.download_button)
        catalog.addLayout(row)
        row = QHBoxLayout()
        detail = QVBoxLayout()
        detail.addWidget(QLabel(tr("Notizen")))
        detail.addWidget(QLabel(tr("Notizzettel zum Reintippen – wird automatisch gespeichert")))
        row.addLayout(detail, 1)
        self.notes_button = QPushButton(tr("Installieren"))
        self.notes_button.clicked.connect(self.toggle_notes)
        row.addWidget(self.notes_button)
        catalog.addLayout(row)
        row = QHBoxLayout()
        detail = QVBoxLayout()
        detail.addWidget(QLabel(tr("Akku")))
        detail.addWidget(QLabel(tr("Für Laptops: Ladestand auf dem Schreibtisch und in der Taskleiste, Warnung bei wenig Akku")))
        row.addLayout(detail, 1)
        self.akku_button = QPushButton(tr("Installieren"))
        self.akku_button.clicked.connect(self.toggle_akku)
        row.addWidget(self.akku_button)
        catalog.addLayout(row)
        self.akku_installed = False
        self.notes_installed = False
        self.message = QLabel()
        self.message.setWordWrap(True)
        layout.addWidget(self.message)
        if not check:
            self.refresh()
            timer = QTimer(self)
            timer.timeout.connect(self.refresh)
            timer.start(2000)

    def section(self, parent, heading):
        card = QFrame()
        card.setObjectName("widgetCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(12, 10, 12, 10)
        title = QLabel(heading)
        title.setFont(QFont("Sans Serif", 12, QFont.Weight.DemiBold))
        layout.addWidget(title)
        parent.addWidget(card)
        return layout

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
        for name, switch in self.switches.items():
            enabled = self.available and (name != "clock" or self.installed) and (
                name != "notes" or self.notes_installed) and (name != "akku" or self.akku_installed)
            switch.setEnabled(enabled)
            monitor = self.monitors[name]
            monitor.setEnabled(enabled)
            if self.available:
                with QSignalBlocker(switch):
                    switch.setChecked(state.get(name, False))
                if name not in NO_MONITOR:
                    self.update_monitors(name, state["screens"], state["targets"].get(name, ""))
        if self.available:
            channels = "\n".join(state["channels"])
            current = self.channels.toPlainText()
            if current != channels and (self.last_channels is None or current == self.last_channels):
                self.channels.setPlainText(channels)
            self.last_channels = channels
        self.save_button.setEnabled(self.available)
        self.update_download_button()

    def update_monitors(self, name, screens, target):
        monitor = self.monitors[name]
        options = ((tr("Hauptmonitor (automatisch)"), ""),) + tuple((screen, screen) for screen in screens)
        if target and target not in screens:
            options += ((f"{target} (getrennt)", target),)
        with QSignalBlocker(monitor):
            if self.monitor_options.get(name) != options:
                monitor.clear()
                for label, screen in options:
                    monitor.addItem(label, screen)
                self.monitor_options[name] = options
            monitor.setCurrentIndex(monitor.findData(target))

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
        self.notes_button.setEnabled(self.available)
        self.akku_button.setEnabled(self.available)
        self.akku_button.setText(tr("Entfernen") if self.akku_installed else tr("Installieren"))
        self.notes_button.setText(tr("Entfernen") if self.notes_installed else tr("Installieren"))
        self.download_button.setEnabled(self.available and not self.loading)
        self.download_button.setText(tr("Entfernen") if self.installed else tr("Lädt …") if self.loading else tr("Herunterladen"))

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
    app.setStyleSheet("QFrame#widgetCard { background: #202634; border-radius: 12px; }")
    check = "--selftest" in sys.argv[1:]
    window = WidgetWindow(check)
    window.show()
    if check:
        app.processEvents()
        return 0
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
