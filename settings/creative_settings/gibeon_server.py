"""Systemsteuerung › Gibeon Server: den eigenen Server im Heimnetz verbinden.

Die Logik (finden, anmelden, Schlüsselbund) steckt in creative_shell.gibeon_server – der
Dateibrowser nutzt sie auch. Hier wird nur angezeigt und angestoßen (im Hintergrund).
"""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

import threading

from PySide6.QtCore import Property, QObject, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices

from creative_shell import gibeon_server as gs


class GibeonServerModel(QObject):
    changed = Signal()
    _fertig = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._busy = False
        self._message = ""
        self._error = False
        self._found = []
        self._v = gs.verbindung()
        self._fertig.connect(self._on_fertig)
        QTimer.singleShot(0, self.search)

    def _arbeit(self, fn, ok_text=""):
        if self._busy:
            return
        self._busy, self._message, self._error = True, tr("Einen Moment …"), False
        self.changed.emit()

        def work():
            try:
                ergebnis = (fn(), ok_text, False)
            except gs.ServerFehler as e:
                ergebnis = (None, str(e), True)
            except Exception as e:  # noqa: BLE001
                ergebnis = (None, str(e), True)
            self._fertig.emit(ergebnis)

        threading.Thread(target=work, daemon=True).start()

    def _on_fertig(self, ergebnis):
        wert, text, fehler = ergebnis
        self._busy = False
        self._v = gs.verbindung()
        if callable(text):
            text = text(wert)
        self._message, self._error = text or "", fehler
        self.changed.emit()

    @Slot()
    def search(self):
        def fn():
            self._found = gs.finden()
            return self._found
        self._arbeit(fn, lambda found: tr("{n} Server im Heimnetz gefunden.", n=len(found)) if found
                     else tr("Kein Gibeon-Server im Heimnetz gefunden – Adresse bitte selbst eintragen."))

    @Slot(str, str, str)
    def connectServer(self, host, user, password):
        self._arbeit(lambda: gs.verbinden(host, user, password),
                     lambda namen: tr("Verbunden – {n} Freigaben stehen jetzt im Dateibrowser links.", n=len(namen)) if namen
                     else tr("Verbunden. Für diesen Benutzer gibt es noch keine Freigaben (Server Center › Freigaben)."))

    @Slot()
    def refresh(self):
        self._arbeit(gs.aktualisieren, lambda namen: tr("{n} Freigaben.", n=len(namen)))

    @Slot()
    def disconnectServer(self):
        self._arbeit(gs.trennen, tr("Getrennt. Die Freigaben sind aus dem Dateibrowser verschwunden."))

    @Slot()
    def openCenter(self):
        host = self._v.get("host") or (self._found[0]["host"] if self._found else gs.STANDARD_HOST)
        QDesktopServices.openUrl(QUrl(f"http://{host}:{gs.CENTER_PORT}"))

    @Slot(bool)
    def setShowInFiles(self, an):
        """Freigaben im Dateibrowser zeigen (an) oder ausblenden (aus) – nur für dieses Konto."""
        gs.setze_anzeigen(an)
        self.changed.emit()

    busy = Property(bool, lambda self: self._busy, notify=changed)
    showInFiles = Property(bool, lambda self: gs.ansicht()["anzeigen"], notify=changed)
    visibleShares = Property("QVariantList",
                             lambda self: [{"share": f, "name": n} for f, n in gs.sichtbare_freigaben(self._v)] if self._v else [],
                             notify=changed)
    message = Property(str, lambda self: self._message, notify=changed)
    error = Property(bool, lambda self: self._error, notify=changed)
    connected = Property(bool, lambda self: bool(self._v), notify=changed)
    host = Property(str, lambda self: self._v.get("host", ""), notify=changed)
    user = Property(str, lambda self: self._v.get("benutzer", ""), notify=changed)
    shares = Property("QStringList", lambda self: list(self._v.get("freigaben", [])), notify=changed)
    found = Property("QVariantList", lambda self: list(self._found), notify=changed)
