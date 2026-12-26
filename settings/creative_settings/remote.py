"""Systemsteuerung › Gibeon Remote: Handys koppeln, die den PC einschalten und steuern dürfen."""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

import subprocess
import sys
import threading
import time
from pathlib import Path

from PySide6.QtCore import QObject, Property, Signal, Slot

for _d in (Path(__file__).resolve().parents[2] / "remote", Path("/usr/lib/gibeon-remote")):
    if (_d / "gibeon_remote").is_dir():
        sys.path.insert(0, str(_d))
        break
from gibeon_remote import kern  # noqa: E402

# direkt von der Webseite (GitHub Pages, ohne Weiterleitung) – der Release-Link über GitHub blieb auf
# manchen Handys bei 100 % hängen
APK = "https://markuspinkall-ux.github.io/creative-os/download/GibeonRemote.apk"


def _dienst(*befehl):
    try:
        subprocess.run(["systemctl", "--user", *befehl, "gibeon-remote.service"], capture_output=True, timeout=15)
    except (OSError, subprocess.SubprocessError):
        pass


class RemoteModel(QObject):
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._qr = ""
        self._neu = ""
        self._karten = []
        self._wol = None
        self._adressen = []
        self.refresh()

    # ---- Anzeige ---------------------------------------------------------------------------------
    @Slot()
    def refresh(self):
        def lauf():
            self._karten = kern.kabel_schnittstellen()
            self._adressen = kern.eigene_adressen()
            self._wol = kern.wol_zustand(self._karten[0][0]) if self._karten else None
            self.changed.emit()
        threading.Thread(target=lauf, daemon=True).start()

    def _geraete(self):
        out = []
        for g in kern.lade_geraete():
            if not g.get("zuletzt"):
                continue
            t = time.localtime(g["zuletzt"])
            out.append({"id": g["id"], "name": g.get("name") or tr("Handy"),
                        "zuletzt": tr("zuletzt {d}", d=time.strftime("%d.%m.%Y, %H:%M", t))})
        return out

    geraete = Property("QVariantList", _geraete, notify=changed)
    qr = Property(str, lambda self: self._qr, notify=changed)          # SVG als data:-Adresse
    wartet = Property(bool, lambda self: bool(self._neu), notify=changed)
    kabel = Property(bool, lambda self: bool(self._karten), notify=changed)
    verbunden = Property(bool, lambda self: any(k[2] for k in self._karten), notify=changed)
    mac = Property(str, lambda self: self._karten[0][1] if self._karten else "", notify=changed)
    adresse = Property(str, lambda self: ", ".join(self._adressen), notify=changed)
    wol = Property(str, lambda self: "" if self._wol is None else ("an" if self._wol else "aus"), notify=changed)
    apk = Property(str, lambda self: APK, constant=True)

    def _apk_qr(self):
        import base64
        return "data:image/svg+xml;base64," + base64.b64encode(kern.qr_svg(APK).encode()).decode()
    apkQr = Property(str, _apk_qr, constant=True)

    def _hinweis(self):
        if not self._karten:
            return tr("Kein Netzwerkkabel gefunden – Einschalten per Handy klappt nur über eine Kabelverbindung. Ausschalten, Neustart und Sperren gehen auch über WLAN.")
        if not any(k[2] for k in self._karten):
            return tr("Das Netzwerkkabel ist nicht eingesteckt – zum Einschalten per Handy muss der PC per Kabel am Router hängen.")
        return ""
    hinweis = Property(str, _hinweis, notify=changed)

    # ---- Kopplung --------------------------------------------------------------------------------
    @Slot()
    def koppeln(self):
        g = kern.neues_geraet(tr("Handy"))
        self._neu = g["id"]
        text = kern.kopplungs_text(g, adressen=self._adressen or None,
                                   mac=self._karten[0][1] if self._karten else None)
        import base64
        self._qr = "data:image/svg+xml;base64," + base64.b64encode(kern.qr_svg(text).encode()).decode()
        self.changed.emit()
        _dienst("enable", "--now")
        _dienst("restart")
        threading.Thread(target=self._warte, args=(g["id"],), daemon=True).start()

    def _warte(self, gid):
        """QR-Code schließen, sobald das Handy sich gemeldet hat (höchstens 10 Minuten)."""
        for _ in range(600):
            if self._neu != gid:
                return
            if any(g["id"] == gid and g.get("zuletzt") for g in kern.lade_geraete()):
                self._neu, self._qr = "", ""
                self.changed.emit()
                return
            time.sleep(1)
        self.abbrechen()

    @Slot()
    def abbrechen(self):
        if self._neu:
            if not any(g["id"] == self._neu and g.get("zuletzt") for g in kern.lade_geraete()):
                kern.entferne_geraet(self._neu)
        self._neu, self._qr = "", ""
        self.changed.emit()

    entsperren = Property(bool, lambda self: kern.entsperren_erlaubt(), notify=changed)

    @Slot(bool)
    def setEntsperren(self, an):
        kern.setze_entsperren(an)
        self.changed.emit()

    @Slot(str)
    def entfernen(self, gid):
        kern.entferne_geraet(gid)
        if not kern.lade_geraete():
            _dienst("stop")
        self.changed.emit()
