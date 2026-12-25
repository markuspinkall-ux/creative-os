"""Gibeon VM – Brücke zwischen Oberfläche (QML) und QEMU."""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

import os
import re
import threading
import time
import urllib.request

from PySide6.QtCore import Property, QObject, QProcess, QTimer, QUrl, Signal, Slot

from . import kern


class GibeonVM(QObject):
    changed = Signal()
    toast = Signal(str)
    _fortschritt = Signal(float, str)
    _danach_starten = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._prozesse = {}          # id → QProcess
        self._laden = None           # {"anteil", "text"} während die Gibeon-ISO lädt
        self._fortschritt.connect(self._fortschritt_setzen)
        self._danach_starten.connect(self.starten)
        self._uhr = QTimer(self, interval=2000, timeout=self.changed.emit)
        self._uhr.start()

    # ---- Zustand ---------------------------------------------------------------------------
    def _maschinen(self):
        out = []
        for vm in kern.alle():
            p = kern.PROFILE[vm["profil"]]
            iso = str(kern.gibeon_iso()) if vm.get("gibeon_iso") else vm.get("iso", "")
            out.append({**vm, "profilName": tr(p["name"]), "profilText": tr(p["text"]),
                        "laeuft": vm["id"] in self._prozesse,
                        "belegt": round(kern.plattengroesse(vm) / 1024 ** 3, 1),
                        "medium": os.path.basename(iso) if iso else "",
                        "mediumDa": bool(iso) and os.path.exists(iso)})
        return out

    maschinen = Property("QVariantList", _maschinen, notify=changed)
    profile = Property("QVariantList", lambda self: [{"id": k, "name": tr(v["name"]), "text": tr(v["text"]),
                                                       "kerne": v["kerne"], "ram": v["ram"], "platte": v["platte"]}
                                                      for k, v in kern.PROFILE.items()], constant=True)
    bereit = Property("QVariantMap", lambda self: dict(zip(("ok", "hinweis"), kern.bereit())), notify=changed)
    laden = Property("QVariantMap", lambda self: self._laden or {}, notify=changed)
    gibeonIsoDa = Property(bool, lambda self: kern.gibeon_iso().exists(), notify=changed)
    maxKerne = Property(int, lambda self: os.cpu_count() or 4, constant=True)

    @Slot(result=int)
    def maxRam(self):
        try:
            with open("/proc/meminfo", encoding="utf-8") as f:
                kb = int(f.readline().split()[1])
            return max(2048, (kb // 1024) * 3 // 4)          # höchstens drei Viertel des echten Speichers
        except (OSError, ValueError, IndexError):
            return 8192

    # ---- Anlegen, ändern, löschen -------------------------------------------------------------
    @Slot(str, str, str, int, int, int, bool, result=str)
    def anlegen(self, name, profil, iso, kerne, ram, platte, gibeon):
        pfad = QUrl(iso).toLocalFile() if iso.startswith("file:") else iso
        vm = kern.neue_maschine(name, profil, pfad, kerne, ram, platte, gibeon)
        self.changed.emit()
        if gibeon and not kern.gibeon_iso().exists():
            self.gibeonLaden()
        return vm["id"]

    @Slot(str, str, "QVariant")
    def aendern(self, vid, feld, wert):
        vm = kern.lade(vid)
        if not vm or vid in self._prozesse:
            return
        if feld in ("kerne", "ram"):
            vm[feld] = kern._grenze(feld, wert)
        elif feld == "name":
            vm["name"] = str(wert).strip()[:60] or vm["name"]
        elif feld == "iso":
            vm["iso"] = QUrl(wert).toLocalFile() if str(wert).startswith("file:") else str(wert or "")
            vm["gibeon_iso"] = False
        elif feld == "gibeon":
            vm["gibeon_iso"] = bool(wert)
            if wert and not kern.gibeon_iso().exists():
                self.gibeonLaden()
        elif feld == "auswerfen":
            vm["iso"], vm["gibeon_iso"] = "", False
        else:
            return
        kern.speichere(vm)
        self.changed.emit()

    @Slot(str)
    def loeschen(self, vid):
        if vid in self._prozesse:
            self.toast.emit(tr("Erst den virtuellen PC ausschalten."))
            return
        kern.loesche(vid)
        self.changed.emit()

    # ---- Starten und stoppen -------------------------------------------------------------------
    @Slot(str)
    def starten(self, vid, ohne_gl=False):
        vm = kern.lade(vid)
        if not vm or vid in self._prozesse:
            return
        ok, hinweis = kern.bereit()
        if not ok:
            self.toast.emit(hinweis)
            return
        if vm.get("gibeon_iso") and not kern.gibeon_iso().exists():
            self.toast.emit(tr("Die Gibeon-OS-ISO lädt noch – der PC startet, sobald sie da ist."))
            self.gibeonLaden(starte=vid)
            return
        fehler = kern.vorbereiten(vm)
        if fehler:
            self.toast.emit(fehler)
            return
        tpm = kern.tpm_starten(vm)
        args = kern.befehl(vm, tpm_sock=tpm, ohne_gl=ohne_gl)
        beginn = time.monotonic()
        proc = QProcess(self)
        proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        meldung = []
        proc.readyReadStandardOutput.connect(lambda: meldung.append(bytes(proc.readAllStandardOutput()).decode(errors="replace")))

        def ende(code, _st, vid=vid):
            self._prozesse.pop(vid, None)
            text = "".join(meldung).strip()
            # 3D-Grafik klappt im Fenster nicht (z. B. Treiber)? Gleich ohne 3D noch einmal
            if (code != 0 and not ohne_gl and time.monotonic() - beginn < 10
                    and kern.PROFILE[vm["profil"]]["grafik"] == "virtio-gl"
                    and re.search(r"\b(e?gl|opengl|virgl|virtio-gpu-gl|virtio-vga-gl)\b", text, re.I)):
                self.toast.emit(tr("3D-Grafik klappt hier nicht – der PC startet mit einfacher Grafik."))
                QTimer.singleShot(300, lambda: self.starten(vid, True))
                return
            if code != 0 and text:
                self.toast.emit(tr("Der virtuelle PC wurde beendet: {v0}", v0=text.splitlines()[-1][:200]))
            self.changed.emit()

        proc.finished.connect(ende)
        proc.start(args[0], args[1:])
        if not proc.waitForStarted(5000):
            self.toast.emit(tr("QEMU startet nicht."))
            return
        self._prozesse[vid] = proc
        vm["gestartet"] = int(time.time())
        kern.speichere(vm)
        if not kern.kvm_da():
            self.toast.emit(kern.bereit()[1])
        self.changed.emit()

    @Slot(str)
    def ausschalten(self, vid):
        """Wie der Ein-/Aus-Knopf am PC: das System fährt selbst herunter."""
        vm = kern.lade(vid)
        if vm and not kern.qmp(vm, "system_powerdown"):
            self.toast.emit(tr("Der virtuelle PC reagiert nicht – „Sofort aus“ nehmen."))

    @Slot(str)
    def sofortAus(self, vid):
        vm = kern.lade(vid)
        proc = self._prozesse.get(vid)
        if vm and not kern.qmp(vm, "quit") and proc:
            proc.kill()

    @Slot(str)
    def neustart(self, vid):
        vm = kern.lade(vid)
        if vm:
            kern.qmp(vm, "system_reset")

    def beenden(self):
        """Beim Schließen von Gibeon VM: laufende PCs weiterlaufen lassen (eigene Fenster)."""
        for proc in self._prozesse.values():
            proc.setParent(None)

    # ---- Gibeon-OS-ISO laden ---------------------------------------------------------------------
    def _fortschritt_setzen(self, anteil, text):
        if anteil < 0:
            self._laden = None
            if text:
                self.toast.emit(text)
        else:
            self._laden = {"anteil": anteil, "text": text}
        self.changed.emit()

    @Slot()
    def gibeonLaden(self, starte=""):
        if self._laden:
            return
        self._laden = {"anteil": 0.0, "text": tr("Gibeon OS wird geladen …")}
        self.changed.emit()
        ziel = kern.gibeon_iso()

        def lauf():
            teil = ziel.with_suffix(".teil")
            try:
                req = urllib.request.Request(kern.GIBEON_ISO_URL, headers={"User-Agent": "Gibeon-VM"})
                with urllib.request.urlopen(req, timeout=30) as r, open(teil, "wb") as f:
                    gesamt = int(r.headers.get("Content-Length") or 0)
                    schon, zuletzt = 0, 0.0
                    while True:
                        block = r.read(1 << 20)
                        if not block:
                            break
                        f.write(block)
                        schon += len(block)
                        if time.monotonic() - zuletzt > 0.4:
                            zuletzt = time.monotonic()
                            mb = schon // (1 << 20)
                            self._fortschritt.emit(schon / gesamt if gesamt else 0.0,
                                                   tr("Gibeon OS wird geladen … {v0} MB", v0=mb))
                with open(teil, "rb") as f:
                    f.seek(32769)
                    if f.read(5) != b"CD001":
                        raise ValueError(tr("Die geladene Datei ist keine ISO."))
                teil.replace(ziel)
                self._fortschritt.emit(-1.0, tr("Gibeon OS ist geladen."))
                if starte:
                    self._danach_starten.emit(starte)
            except (OSError, ValueError) as e:
                try:
                    teil.unlink()
                except OSError:
                    pass
                self._fortschritt.emit(-1.0, tr("Gibeon OS ließ sich nicht laden: {v0}", v0=e))

        threading.Thread(target=lauf, daemon=True).start()
