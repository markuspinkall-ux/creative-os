"""KI-Updates (Systemsteuerung › KI-Updates): alle eingerichteten KIs auf einen Blick – mit
„Update verfügbar“ und einem Knopf zum Aktualisieren.

Geprüft wird ohne etwas herunterzuladen:
* Gibeon (Sprachassistent): Spracherkennung und Vorlese-Stimmen – stimmen die Dateien mit der Liste
  überein, die das aktuelle Gibeon OS mitbringt (Größe)? Sonst gibt es eine neuere Fassung.
* KI-Helfer (Qwen): dasselbe für das Sprachmodell; liegt noch ein altes Modell da (z. B. vor Qwen 4),
  ist das ein Update.
* 3D Studio (TRELLIS, TRELLIS.2), Bildgenerator, Musik, Stimmenklon: Container auf ghcr.io – ein neuerer
  Stand auf dem Server als der geladene ist ein Update. Aktualisieren lädt nur die geänderten Teile.

Aktualisiert wird mit den Einrichtungsprogrammen der KIs selbst (sie setzen abgebrochene Downloads
fort und prüfen Prüfsummen); die systemweiten Modelle brauchen dafür einmal das Administrator-Passwort.
"""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

import json
import os
import re
import subprocess
import threading
import urllib.request
from pathlib import Path

from PySide6.QtCore import QObject, QProcess, Property, Signal, Slot

LIB = Path(os.environ.get("GIBEON_KI_LIB", "/usr/lib/creative-ki"))
VAR = Path(os.environ.get("GIBEON_KI_VAR", "/var/lib/creative-ki"))
KI_SETUP = "/usr/libexec/creative-ki-setup"
REGISTRY = "ghcr.io"


def _daten():
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")


def _json(pfad):
    try:
        return json.loads(Path(pfad).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _groesse_ok(pfad, d):
    try:
        st = Path(pfad).stat()
    except OSError:
        return False
    return "groesse" not in d or st.st_size == d["groesse"]


# ---- die einzelnen KIs ------------------------------------------------------------------------
def container_komponenten():
    d = _daten()
    return [
        {"key": "trellis", "name": "3D Studio – TRELLIS", "image": "ghcr.io/markuspinkall-ux/creative-trellis:latest",
         "marke": d / "creative-3d" / "trellis-ready", "befehl": ["/usr/lib/creative-3d/creative3d-setup"]},
        {"key": "trellis2", "name": "3D Studio – TRELLIS.2", "image": "ghcr.io/markuspinkall-ux/creative-trellis2:latest",
         "marke": d / "creative-3d" / "trellis2-ready",
         "befehl": ["/usr/lib/creative-3d/creative3d-setup", "--modell", "trellis2"]},
        {"key": "bildgenerator", "name": "KI-Bildgenerator (FLUX)", "image": "ghcr.io/markuspinkall-ux/gibeon-bildgenerator:latest",
         "marke": d / "gibeon-bildgenerator" / "bereit", "befehl": ["/usr/lib/gibeon-bildgenerator/gibeon-bildgenerator-setup"]},
        {"key": "musik", "name": "KI-Musik (ACE-Step)", "image": "ghcr.io/markuspinkall-ux/gibeon-musik:latest",
         "marke": d / "gibeon-musik" / "bereit", "befehl": ["/usr/lib/gibeon-musik/gibeon-musik-setup"]},
        {"key": "stimmenklon", "name": "Stimmenklon (Chatterbox)", "image": "ghcr.io/markuspinkall-ux/gibeon-stimmen:latest",
         "marke": d / "gibeon-stimmen" / "bereit", "befehl": ["/usr/lib/gibeon-stimmen/gibeon-stimmen-setup"]},
    ]


def qwen_stand():
    """(eingerichtet, aktuell, name) des KI-Helfers."""
    liste = _json(LIB / "modelle.json")
    ordner = VAR / "modelle"
    vorhanden = list(ordner.glob("*.gguf")) if ordner.is_dir() else []
    if not vorhanden:
        return False, True, ""
    for key, info in liste.items():
        teile = info.get("dateien") or [{"datei": info["datei"], "groesse": info["groesse"]}]
        if all(_groesse_ok(ordner / t["datei"], t) for t in teile):
            return True, True, info.get("name", key)
    key = next(iter(liste), "")
    return True, False, liste.get(key, {}).get("name", key)


def sprache_stand():
    """(eingerichtet, aktuell) der Spracherkennung: liegt nur ein älteres Modell da, ist das ein Update."""
    liste = _json(LIB / "sprache.json")
    basis = VAR / "sprache"
    if not basis.is_dir() or not any(p.is_dir() for p in basis.iterdir()):
        return False, True
    for info in liste.values():
        ordner = basis / info["ordner"]
        if ordner.is_dir() and all(_groesse_ok(ordner / d["datei"], d) for d in info["dateien"]):
            return True, True
    return True, False


def stimmen_stand():
    """Eingerichtete Vorlese-Stimmen und die davon, die nicht mehr zur Liste passen."""
    liste = _json(LIB / "stimmen.json")
    da, alt = [], []
    for key, info in liste.items():
        dateien = info.get("dateien") or []
        if not any((VAR / "stimmen" / d["datei"]).exists() for d in dateien):
            continue
        da.append(key)
        if not all(_groesse_ok(VAR / "stimmen" / d["datei"], d) for d in dateien):
            alt.append(key)
    return da, alt


def _token(repo):
    url = f"https://{REGISTRY}/token?scope=repository:{repo}:pull&service={REGISTRY}"
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Gibeon-OS"}), timeout=15) as r:
        return json.loads(r.read().decode()).get("token", "")


def entfernter_digest(image):
    """Digest des neuesten Stands auf ghcr.io (nur der Kopf der Antwort, kein Download)."""
    m = re.match(r"^ghcr\.io/([^:]+):(.+)$", image)
    if not m:
        return ""
    repo, tag = m.groups()
    kopf = {"Authorization": "Bearer " + _token(repo), "User-Agent": "Gibeon-OS",
            "Accept": ", ".join(("application/vnd.oci.image.index.v1+json",
                                 "application/vnd.docker.distribution.manifest.list.v2+json",
                                 "application/vnd.oci.image.manifest.v1+json",
                                 "application/vnd.docker.distribution.manifest.v2+json"))}
    req = urllib.request.Request(f"https://{REGISTRY}/v2/{repo}/manifests/{tag}", headers=kopf, method="HEAD")
    with urllib.request.urlopen(req, timeout=15) as r:
        return r.headers.get("Docker-Content-Digest", "")


def lokale_digests(image):
    try:
        p = subprocess.run(["podman", "image", "inspect", "--format", "{{json .RepoDigests}}", image],
                           capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if p.returncode != 0:
        return None
    try:
        return {x.split("@", 1)[1] for x in json.loads(p.stdout or "[]") if "@" in x}
    except ValueError:
        return set()


def container_stand(k, entfernt=entfernter_digest, lokal=lokale_digests):
    """'fehlt' (nicht eingerichtet), 'aktuell', 'update' oder 'unbekannt' (offline)."""
    if not Path(k["marke"]).exists():
        return "fehlt"
    digests = lokal(k["image"])
    if digests is None:
        return "update"            # eingerichtet, aber der Container fehlt – neu laden
    try:
        neu = entfernt(k["image"])
    except Exception:  # noqa: BLE001 – offline, Server nicht erreichbar
        return "unbekannt"
    if not neu:
        return "unbekannt"
    return "aktuell" if neu in digests else "update"


# ---- Modell für die Seite --------------------------------------------------------------------
class KiUpdatesModel(QObject):
    changed = Signal()
    _fertig = Signal(list)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._rows = []
        self._busy = False
        self._laeuft = ""            # key der KI, die gerade aktualisiert wird
        self._warteschlange = []
        self._proc = None
        self._fertig.connect(self._uebernehmen)

    rows = Property("QVariantList", lambda self: self._rows, notify=changed)
    busy = Property(bool, lambda self: self._busy, notify=changed)
    running = Property(str, lambda self: self._laeuft, notify=changed)
    updates = Property(int, lambda self: sum(1 for r in self._rows if r["status"] == "update"), notify=changed)

    @Slot()
    def check(self):
        if self._busy:
            return
        self._busy = True
        self.changed.emit()
        threading.Thread(target=lambda: self._fertig.emit(self.pruefe()), daemon=True).start()

    def pruefe(self):
        rows = []
        ein, aktuell, name = qwen_stand()
        if ein:
            rows.append(self._row("qwen", tr("KI-Helfer – {v0}", v0=name or "Qwen"), aktuell,
                                  tr("Sprachmodell für den KI-Chat und Gibeon"), system=True))
        ein, aktuell = sprache_stand()
        if ein:
            rows.append(self._row("sprache", tr("Gibeon – Spracherkennung"), aktuell,
                                  tr("Versteht „Hey Gibeon“ und deine Befehle"), system=True))
        da, alt = stimmen_stand()
        if da:
            rows.append(self._row("stimmen", tr("Gibeon – Stimmen"), not alt,
                                  tr("Vorlese-Stimmen: {v0}", v0=", ".join(s.capitalize() for s in da)), system=True))
        for k in container_komponenten():
            st = container_stand(k)
            if st == "fehlt":
                continue
            rows.append({"key": k["key"], "name": k["name"], "status": st, "system": False,
                         "hint": tr("Container und Modelle – Aktualisieren lädt nur Geändertes"), "note": "",
                         "progress": 0})
        return rows

    @staticmethod
    def _row(key, name, aktuell, hint, system):
        return {"key": key, "name": name, "status": "aktuell" if aktuell else "update", "hint": hint,
                "system": system, "note": "", "progress": 0}

    def _uebernehmen(self, rows):
        self._rows = rows
        self._busy = False
        self.changed.emit()

    def _setze(self, key, **werte):
        self._rows = [dict(r, **werte) if r["key"] == key else r for r in self._rows]
        self.changed.emit()

    # ---- aktualisieren -------------------------------------------------------------------------
    def befehle(self, key):
        """Die Programme, die eine KI aktualisieren (nacheinander)."""
        if key == "qwen":
            return [["pkexec", KI_SETUP, "laden", next(iter(_json(LIB / "modelle.json")), "qwen4")]]
        if key == "sprache":
            return [["pkexec", KI_SETUP, "sprache"]]
        if key == "stimmen":
            da, alt = stimmen_stand()
            return [["pkexec", KI_SETUP, "stimme", s] for s in (alt or da)]
        k = next((k for k in container_komponenten() if k["key"] == key), None)
        return [k["befehl"]] if k else []

    @Slot(str)
    def update(self, key):
        if self._laeuft:
            if key not in self._warteschlange:
                self._warteschlange.append(key)
                self._setze(key, note=tr("wartet …"))
            return
        schritte = self.befehle(key)
        if not schritte:
            return
        self._laeuft = key
        self._setze(key, status="laeuft", note=tr("startet …"), progress=0)
        self._starte(key, schritte)

    @Slot()
    def updateAll(self):
        for r in self._rows:
            if r["status"] == "update":
                self.update(r["key"])

    def _starte(self, key, schritte):
        befehl, rest = schritte[0], schritte[1:]
        proc = QProcess(self)
        proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        puffer = {"fehler": ""}

        def lesen():
            for zeile in bytes(proc.readAllStandardOutput()).decode(errors="replace").splitlines():
                self._zeile(key, zeile, puffer)

        def ende(code, _status):
            lesen()
            if code == 0 and not puffer["fehler"] and rest:
                self._starte(key, rest)
                return
            self._proc = None
            if code == 0 and not puffer["fehler"]:
                self._setze(key, status="aktuell", note=tr("aktualisiert"), progress=100)
            else:
                self._setze(key, status="update", note=puffer["fehler"] or tr("Abgebrochen"), progress=0)
            self._laeuft = ""
            self.changed.emit()
            if self._warteschlange:
                self.update(self._warteschlange.pop(0))

        proc.readyReadStandardOutput.connect(lesen)
        proc.finished.connect(ende)
        self._proc = proc
        proc.start(befehl[0], befehl[1:])

    def _zeile(self, key, zeile, puffer):
        zeile = zeile.strip()
        m = re.match(r"^FORTSCHRITT (\d+) (.*)$", zeile)
        if m:
            self._setze(key, progress=int(m.group(1)), note=tr(m.group(2)))
            return
        m = re.match(r"^STEP (\d+) (\d+) (.*)$", zeile)
        if m:
            n, gesamt = int(m.group(1)), max(1, int(m.group(2)))
            self._setze(key, progress=int(100 * (n - 1) / gesamt), note=tr(m.group(3)))
            return
        m = re.match(r"^FEHLER:? (.*)$", zeile)
        if m:
            puffer["fehler"] = tr(m.group(1))

    @Slot()
    def cancel(self):
        self._warteschlange.clear()
        if self._proc is not None:
            self._proc.kill()
