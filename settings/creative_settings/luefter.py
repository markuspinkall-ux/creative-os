"""Lüfter (Systemsteuerung › Lüfter) – Kurven für Grafikkarte und Gehäuselüfter.

Anzeigen geht ohne Rechte: Zustand vom Dienst gibeon-luefter (/run/gibeon-luefter/status.json),
läuft er nicht, direkt aus /sys/class/hwmon und nvidia-smi. Übernehmen schreibt die Einstellungen über
/usr/libexec/gibeon-luefter-helper (pkexec, Administrator-Passwort, 5 Minuten gemerkt).
"""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

import copy
import json
import shutil
import threading

from . import luefter_kern as kern

HELPER = "/usr/libexec/gibeon-luefter-helper"


def zustand_direkt():
    """Ohne Dienst: was sich ohne root lesen lässt."""
    from .gpu import read_gpu
    g = read_gpu() or {}
    return {"cpu": kern.cpu_temp(), "gpu": g.get("temp"), "notfall": False, "dienst": False,
            "grafikkarte": {"name": g.get("name", ""), "modus": "auto", "min": kern.GPU_MIN if g.get("vendor") == "nvidia" else 0,
                            "steuerbar": g.get("vendor") in ("nvidia", "amd"),
                            "prozent": [g["fan"]] if g.get("fan") is not None else []},
            "luefter": [{**{k: l[k] for k in ("id", "chip", "label", "rpm", "steuerbar")}, "name": "", "gesteuert": False,
                         "prozent": round(l["pwm"] / 2.55) if l["pwm"] is not None else None}
                        for l in kern.gehaeuse_luefter()],
            "fehler": []}


def zustand():
    st = kern.status_lesen()
    if st is None:
        return zustand_direkt()
    st["dienst"] = True
    return st


try:
    from PySide6.QtCore import Property, QObject, QProcess, QTimer, Signal, Slot
except ImportError:
    QObject = None

if QObject is not None:
    class LuefterModel(QObject):
        changed = Signal()
        _got = Signal(object)

        def __init__(self, parent=None):
            super().__init__(parent)
            self._st = {}
            self._gespeichert = kern.laden()
            self._konf = copy.deepcopy(self._gespeichert)
            self._busy = False
            self._note = ""
            self._neustart = False
            self._got.connect(self._set)
            self._timer = QTimer(self)
            self._timer.setInterval(2000)
            self._timer.timeout.connect(self.refresh)

        # ---- Live-Werte -------------------------------------------------------------------
        @Slot(bool)
        def setActive(self, on):
            if on:
                self.refresh()
                self._timer.start()
            else:
                self._timer.stop()

        @Slot()
        def refresh(self):
            threading.Thread(target=lambda: self._got.emit(zustand()), daemon=True).start()

        def _set(self, st):
            self._st = st or {}
            self.changed.emit()

        # ---- Einstellungen ----------------------------------------------------------------
        def _gruppe(self, g):
            return self._konf["grafikkarte" if g == "gpu" else "gehaeuse"]

        @Slot(str, str)
        def setMode(self, g, modus):
            if modus not in kern.MODI:
                return
            grp = self._gruppe(g)
            if modus == "eigen" and grp["modus"] not in ("auto", "eigen"):
                # eigene Kurve startet mit der Kurve, die gerade gewählt war
                grp["kurve"] = copy.deepcopy(kern.PROFILE["grafikkarte" if g == "gpu" else "gehaeuse"][grp["modus"]])
            grp["modus"] = modus
            self._note = ""
            self.changed.emit()

        @Slot(str, int, float, float)
        def setPoint(self, g, i, t, p):
            """Punkt i der Kurve verschieben (aus dem Diagramm) – wechselt auf „Eigene Kurve“."""
            grp = self._gruppe(g)
            if grp["modus"] == "auto":
                return                      # bei „Automatisch“ gibt es kein Diagramm
            if grp["modus"] != "eigen":
                self.setMode(g, "eigen")
            k = grp["kurve"]
            if not 0 <= i < len(k):
                return
            lo = k[i - 1][0] + 1 if i > 0 else 20
            hi = k[i + 1][0] - 1 if i + 1 < len(k) else 100
            k[i] = [round(max(lo, min(hi, t))), round(max(0, min(100, p)))]
            self.changed.emit()

        @Slot(str)
        def setSource(self, quelle):
            if quelle in kern.QUELLEN:
                self._konf["gehaeuse"]["quelle"] = quelle
                self.changed.emit()

        @Slot(str, str)
        def setFanName(self, lid, name):
            e = self._konf["luefter"].setdefault(lid, {"name": "", "gesteuert": True})
            e["name"] = name.strip()[:40]
            self.changed.emit()

        @Slot(str, bool)
        def setFanControlled(self, lid, on):
            e = self._konf["luefter"].setdefault(lid, {"name": "", "gesteuert": True})
            e["gesteuert"] = bool(on)
            self.changed.emit()

        @Slot()
        def reset(self):
            self._konf = copy.deepcopy(self._gespeichert)
            self._note = ""
            self.changed.emit()

        @Slot()
        def apply(self):
            if self._busy:
                return
            try:
                daten = kern.pruefen(self._konf)
            except kern.KonfigFehler as e:
                self._note = str(e)
                self.changed.emit()
                return
            self._busy = True
            self._note = ""
            self.changed.emit()
            proc = QProcess(self)

            def fertig(code, _status=None):
                self._busy = False
                if code == 0:
                    self._gespeichert = copy.deepcopy(daten)
                    self._note = tr("Übernommen – die Lüfter folgen jetzt deinen Einstellungen.")
                elif code in (126, 127):
                    self._note = tr("Abgebrochen – ohne Administrator-Passwort bleibt alles wie es war.")
                else:
                    err = bytes(proc.readAllStandardError()).decode(errors="replace").strip()
                    self._note = tr("Konnte nicht übernommen werden. ") + err
                self.changed.emit()
                self.refresh()

            proc.finished.connect(fertig)
            proc.start("pkexec", [HELPER, "speichern"])
            proc.write(json.dumps(daten).encode())
            proc.closeWriteChannel()

        @Slot()
        def unlockBoard(self):
            if self._busy:
                return
            self._busy = True
            self._note = tr("Mainboard-Lüfter werden freigeschaltet …")
            self.changed.emit()
            proc = QProcess(self)

            def fertig(code, _status=None):
                self._busy = False
                out = bytes(proc.readAllStandardOutput()).decode(errors="replace").strip()
                if code == 0 and out == "neustart":
                    self._neustart = True
                    self._note = tr("Freigeschaltet. Nach dem nächsten Neustart erscheinen die Gehäuselüfter hier.")
                elif code == 0:
                    self._note = tr("Der Lüfter-Chip ist schon freigeschaltet – dein Mainboard gibt seine Lüfter leider nicht an Linux heraus.")
                elif code in (126, 127):
                    self._note = tr("Abgebrochen.")
                else:
                    self._note = bytes(proc.readAllStandardError()).decode(errors="replace").strip()
                self.changed.emit()

            proc.finished.connect(fertig)
            proc.start("pkexec", [HELPER, "mainboard"])

        # ---- für die Seite ----------------------------------------------------------------
        def _kurve(self, g):
            grp = self._gruppe(g)
            name = "grafikkarte" if g == "gpu" else "gehaeuse"
            return kern.kurve_fuer(name, grp["modus"], grp["kurve"]) or kern.PROFILE[name]["ausgewogen"]

        def _fans(self):
            out = []
            for l in self._st.get("luefter", []):
                e = self._konf["luefter"].get(l["id"], {})
                out.append({"id": l["id"], "label": l.get("label", ""), "name": e.get("name") or "",
                            "anzeige": e.get("name") or l.get("label") or l["id"],
                            "rpm": l.get("rpm"), "prozent": l.get("prozent"), "steuerbar": l.get("steuerbar", False),
                            "gesteuert": e.get("gesteuert", True), "aktiv": l.get("gesteuert", False)})
            return out

        status = Property("QVariantMap", lambda self: self._st, notify=changed)
        fans = Property("QVariantList", _fans, notify=changed)
        gpuMode = Property(str, lambda self: self._konf["grafikkarte"]["modus"], notify=changed)
        caseMode = Property(str, lambda self: self._konf["gehaeuse"]["modus"], notify=changed)
        caseSource = Property(str, lambda self: self._konf["gehaeuse"]["quelle"], notify=changed)
        gpuCurve = Property("QVariantList", lambda self: self._kurve("gpu"), notify=changed)
        caseCurve = Property("QVariantList", lambda self: self._kurve("case"), notify=changed)
        dirty = Property(bool, lambda self: kern.pruefen(self._konf) != self._gespeichert if self._valid() else True, notify=changed)
        busy = Property(bool, lambda self: self._busy, notify=changed)
        note = Property(str, lambda self: self._note, notify=changed)
        needsRestart = Property(bool, lambda self: self._neustart, notify=changed)
        canSave = Property(bool, lambda self: shutil.which("pkexec") is not None, notify=changed)
        safety = Property("QVariantList", lambda self: [kern.NOT_GPU, kern.NOT_CPU], constant=True)

        def _valid(self):
            try:
                kern.pruefen(self._konf)
                return True
            except kern.KonfigFehler:
                return False


if __name__ == "__main__":   # Fehlersuche: python3 -m creative_settings.luefter
    print(json.dumps(zustand(), ensure_ascii=False, indent=1, default=str))
