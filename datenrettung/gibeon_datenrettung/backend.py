"""Gibeon Datenrettung – Verbindung zwischen Kern und Oberfläche."""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

import os
import shutil
import signal
import subprocess
import threading
import time
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import (QAbstractListModel, QModelIndex, QObject, Property, QTimer, QUrl, Qt, Signal, Slot)

from . import kern


class FundModel(QAbstractListModel):
    """Gefundene Fotos und Videos, nach Datum sortiert, mit Filter (alle/foto/video)."""
    ROLLEN = {Qt.UserRole + 1: b"pfad", Qt.UserRole + 2: b"datum", Qt.UserRole + 3: b"art",
              Qt.UserRole + 4: b"teilweise", Qt.UserRole + 5: b"gewaehlt", Qt.UserRole + 6: b"nr"}
    zaehlerGeaendert = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._alle = []          # dicts: pfad, datum(datetime|None), art, teilweise, gewaehlt
        self._sicht = []
        self._filter = "alle"

    def roleNames(self):
        return self.ROLLEN

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._sicht)

    def data(self, index, rolle=Qt.DisplayRole):
        if not index.isValid() or index.row() >= len(self._sicht):
            return None
        f = self._alle[self._sicht[index.row()]]
        name = self.ROLLEN.get(rolle)
        if name == b"pfad":
            return QUrl.fromLocalFile(f["pfad"]).toString()
        if name == b"datum":
            return f["datum"].strftime("%d.%m.%Y") if f["datum"] else tr("ohne Datum")
        if name == b"nr":
            return self._sicht[index.row()]
        return f.get(name.decode())

    def _baue(self):
        self.beginResetModel()
        idx = [i for i, f in enumerate(self._alle) if self._filter == "alle" or f["art"] == self._filter]
        idx.sort(key=lambda i: (self._alle[i]["datum"] is None, self._alle[i]["datum"] or datetime.min, i))
        self._sicht = idx
        self.endResetModel()
        self.zaehlerGeaendert.emit()

    def leeren(self):
        self._alle = []
        self._baue()

    def dazu(self, eintraege):
        if eintraege:
            self._alle.extend(eintraege)
            self._baue()

    def setze_filter(self, f):
        self._filter = f
        self._baue()

    def umschalten(self, nr):
        if 0 <= nr < len(self._alle):
            self._alle[nr]["gewaehlt"] = not self._alle[nr]["gewaehlt"]
            try:
                zeile = self._sicht.index(nr)
                i = self.index(zeile)
                self.dataChanged.emit(i, i, [Qt.UserRole + 5])
            except ValueError:
                pass
            self.zaehlerGeaendert.emit()

    def alle_waehlen(self, an):
        for i in self._sicht:
            self._alle[i]["gewaehlt"] = an
        if self._sicht:
            self.dataChanged.emit(self.index(0), self.index(len(self._sicht) - 1), [Qt.UserRole + 5])
        self.zaehlerGeaendert.emit()

    def gewaehlte(self):
        return [(f["pfad"], f["datum"]) for f in self._alle if f["gewaehlt"]]

    def zahlen(self):
        fotos = sum(1 for f in self._alle if f["art"] == "foto")
        return fotos, len(self._alle) - fotos, sum(1 for f in self._alle if f["gewaehlt"])

    def monat(self):
        daten = sorted(f["datum"] for f in self._alle if f["datum"])
        return daten


class Rettung(QObject):
    changed = Signal()
    meldung = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._phase = "wahl"           # wahl | kopie | suche | fertig
        self._laufwerke = []
        self._wahl = -1                # Index in laufwerke, -2 = Abbild-Datei
        self._abbild_datei = ""
        self._ablage = str(Path.home() / "Datenrettung")
        self._arbeit = None
        self._proc = None
        self._groesse = 0
        self._karte = {"anteil": 0.0, "gelesen": 0, "unlesbar": 0, "stellen": 0, "gesamt": 0, "bereiche": []}
        self._felder = ["o"] * 384
        self._kopie_start = 0
        self._such_anteil = 0.0
        self._such_start = 0
        self._bekannt = set()
        self._fehler = ""
        self._gespeichert = ""
        self._speichert = False
        self._name = ""
        self.funde = FundModel(self)
        self.funde.zaehlerGeaendert.connect(self.changed)
        self._takt = QTimer(self)
        self._takt.setInterval(1000)
        self._takt.timeout.connect(self._tick)
        self._pruefung = threading.Lock()
        self.neuLaden()

    # ---- Eigenschaften ---------------------------------------------------------------------------
    phase = Property(str, lambda s: s._phase, notify=changed)
    laufwerke = Property("QVariantList", lambda s: s._laufwerke, notify=changed)
    wahl = Property(int, lambda s: s._wahl, notify=changed)
    abbildDatei = Property(str, lambda s: os.path.basename(s._abbild_datei), notify=changed)
    ablage = Property(str, lambda s: s._ablage, notify=changed)
    fehler = Property(str, lambda s: s._fehler, notify=changed)
    felder = Property("QVariantList", lambda s: s._felder, notify=changed)
    gespeichert = Property(str, lambda s: s._gespeichert, notify=changed)
    speichert = Property(bool, lambda s: s._speichert, notify=changed)
    name = Property(str, lambda s: s._name, notify=changed)
    fundeModell = Property(QObject, lambda s: s.funde, constant=True)
    eigeneKopie = Property(bool, lambda s: s._wahl != -2, notify=changed)

    def _kopie_anteil(self):
        return float(self._karte.get("anteil") or 0)
    kopieAnteil = Property(float, _kopie_anteil, notify=changed)
    suchAnteil = Property(float, lambda s: s._such_anteil, notify=changed)
    stellen = Property(int, lambda s: int(self_stellen(s)), notify=changed)

    def _kopie_text(self):
        g, gesamt = self._karte.get("gelesen", 0), self._karte.get("gesamt", 0) or self._groesse
        rest = None
        a = self._kopie_anteil()
        if a > 0.02 and self._kopie_start:
            rest = (time.time() - self._kopie_start) * (1 - a) / a
        return tr("{a} von {b} gelesen", a=kern._gb(g), b=kern._gb(gesamt)) + (" · " + kern.dauer(rest) if rest else "")
    kopieText = Property(str, _kopie_text, notify=changed)

    def _such_text(self):
        a = self._such_anteil
        rest = (time.time() - self._such_start) * (1 - a) / a if a > 0.02 and self._such_start else None
        return tr("{p} % durchsucht", p=int(a * 100)) + (" · " + kern.dauer(rest) if rest and self._phase == "suche" else "")
    suchText = Property(str, _such_text, notify=changed)

    fotos = Property(int, lambda s: s.funde.zahlen()[0], notify=changed)
    videos = Property(int, lambda s: s.funde.zahlen()[1], notify=changed)
    gewaehlt = Property(int, lambda s: s.funde.zahlen()[2], notify=changed)

    def _zielordner(self):
        return str(kern.bilder_ordner() / tr("Gerettet {d}", d=datetime.now().strftime("%d.%m.%Y")))
    zielordner = Property(str, _zielordner, notify=changed)
    zielKurz = Property(str, lambda s: tr("Bilder › Gerettet {d}", d=datetime.now().strftime("%d.%m.")), notify=changed)

    def _platz_ok(self):
        if self._wahl < 0 or self._wahl >= len(self._laufwerke):
            return True
        return kern.freier_platz(self._ablage) > self._laufwerke[self._wahl]["groesse"] * 1.02
    platzOk = Property(bool, _platz_ok, notify=changed)
    platzText = Property(str, lambda s: tr("{f} frei", f=kern._gb(kern.freier_platz(s._ablage))), notify=changed)

    # ---- Auswahl ---------------------------------------------------------------------------------
    @Slot()
    def neuLaden(self):
        self._laufwerke = kern.laufwerke()
        if self._wahl >= len(self._laufwerke):
            self._wahl = -1
        if self._wahl == -1 and self._laufwerke:
            self._wahl = 0
        self.changed.emit()

    @Slot(int)
    def waehle(self, i):
        self._wahl = i
        self.changed.emit()

    @Slot(str)
    def abbildWaehlen(self, url):
        pfad = QUrl(url).toLocalFile() or url
        if pfad and os.path.isfile(pfad):
            self._abbild_datei = pfad
            self._wahl = -2
        self.changed.emit()

    @Slot(str)
    def ablageWaehlen(self, url):
        pfad = QUrl(url).toLocalFile() or url
        if pfad and os.path.isdir(pfad):
            self._ablage = pfad
        self.changed.emit()

    # ---- Ablauf ----------------------------------------------------------------------------------
    @Slot()
    def starten(self):
        self._fehler, self._gespeichert = "", ""
        self.funde.leeren()
        self._bekannt = set()
        self._such_anteil = 0.0
        self._karte = kern.lies_mapfile("", 0)
        if self._wahl == -2:
            self._name = os.path.basename(self._abbild_datei)
            self._arbeit = Path(self._abbild_datei).with_suffix("").parent / (Path(self._abbild_datei).stem + " – Funde")
            self._arbeit.mkdir(parents=True, exist_ok=True)
            self._abbild = Path(self._abbild_datei)
            self._groesse = self._abbild.stat().st_size
            return self._suche_starten()
        if not (0 <= self._wahl < len(self._laufwerke)):
            return
        lw = self._laufwerke[self._wahl]
        self._name = lw["name"]
        self._groesse = lw["groesse"]
        if not self._platz_ok():
            self._fehler = tr("Für die Kopie ist nicht genug Platz frei. Wähle einen anderen Speicherort.")
            self.changed.emit()
            return
        self._arbeit = kern.arbeitsordner(self._ablage)
        self._arbeit.mkdir(parents=True, exist_ok=True)
        self._abbild = self._arbeit / "karte.img"
        self._map = self._arbeit / "karte.map"
        self._phase = "kopie"
        self._kopie_start = time.time()
        self._karte = kern.lies_mapfile("", self._groesse)
        self._felder = kern.landkarte(self._karte)
        try:
            self._proc = subprocess.Popen(kern.kopie_befehl(lw["pfad"], self._abbild, self._map),
                                          stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        except OSError as e:
            self._phase, self._fehler = "wahl", str(e)
        self._takt.start()
        self.changed.emit()

    def _suche_starten(self, heic=True):
        self._phase = "suche"
        self._heic = heic
        self._such_start = time.time()
        try:
            (self._arbeit / "photorec.log").unlink(missing_ok=True)
        except OSError:
            pass
        try:
            self._proc = subprocess.Popen(kern.suche_befehl(self._abbild, self._arbeit, heic), cwd=str(self._arbeit),
                                          stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                          start_new_session=True)
        except OSError as e:
            self._phase, self._fehler = "wahl", tr("PhotoRec fehlt: {e}", e=e)
        self._takt.start()
        self.changed.emit()

    def _tick(self):
        if self._phase == "kopie":
            try:
                self._karte = kern.lies_mapfile(self._map.read_text(), self._groesse)
                self._felder = kern.landkarte(self._karte)
            except OSError:
                pass
            if self._proc and self._proc.poll() is not None:
                code = self._proc.returncode
                fehler = (self._proc.stderr.read() or "").strip() if self._proc.stderr else ""
                self._proc = None
                if code == 0 and self._abbild.exists():
                    self._karte = kern.lies_mapfile(self._map.read_text(), self._groesse)
                    self._felder = kern.landkarte(self._karte)
                    self._suche_starten()
                    return
                self._takt.stop()
                self._phase = "wahl"
                self._fehler = tr("Die Kopie wurde abgebrochen.") if code in (126, 127) else (fehler or tr("Die Kopie ist fehlgeschlagen (Fehler {c}).", c=code))
            self.changed.emit()
        elif self._phase == "suche":
            if self._proc:
                pos = kern.lese_position(self._proc.pid, self._abbild)
                if pos is not None and self._groesse:
                    self._such_anteil = max(self._such_anteil, min(0.999, pos / self._groesse))
            threading.Thread(target=self._neue_funde, daemon=True).start()
            if self._proc and self._proc.poll() is not None:
                self._proc = None
                if self._heic and kern.photorec_syntaxfehler(self._arbeit):
                    return self._suche_starten(heic=False)      # ältere PhotoRec-Fassung ohne HEIC
                self._such_anteil = 1.0
                QTimer.singleShot(1800, self._abschluss)
            self.changed.emit()

    def _neue_funde(self):
        if not self._pruefung.acquire(blocking=False):
            return
        try:
            neu = kern.funde(self._arbeit, self._bekannt)
            eintraege = []
            for p in neu[:400]:
                self._bekannt.add(p)
                datum, teilweise = kern.untersuche(p)
                eintraege.append({"pfad": p, "datum": datum, "art": kern.art_von(p), "teilweise": teilweise,
                                  "gewaehlt": True})
            if eintraege:
                QTimer.singleShot(0, self, lambda: self.funde.dazu(eintraege))
        finally:
            self._pruefung.release()

    def _abschluss(self):
        # letzte Funde einsammeln (auch die eben noch geschriebenen)
        threading.Thread(target=lambda: (time.sleep(1.6), self._neue_funde()), daemon=True).start()
        self._phase = "fertig"
        self._takt.stop()
        self.changed.emit()

    @Slot()
    def anhalten(self):
        if self._proc and self._proc.poll() is None:
            try:
                if self._phase == "suche":
                    os.killpg(self._proc.pid, signal.SIGTERM)
                else:
                    self._proc.terminate()   # pkexec reicht das Signal an ddrescue weiter
            except OSError:
                pass
        if self._phase == "suche":
            self._proc = None
            self._abschluss()
        elif self._phase == "kopie":
            self._takt.stop()
            self._proc = None
            self._phase = "wahl"
            self._fehler = tr("Kopie angehalten. Beim nächsten Start fängt Gibeon wieder von vorn an.")
            self.changed.emit()

    @Slot()
    def neuAnfangen(self):
        self.anhalten()
        self._phase = "wahl"
        self._fehler, self._gespeichert = "", ""
        self.funde.leeren()
        self.neuLaden()

    # ---- Galerie ---------------------------------------------------------------------------------
    @Slot(str)
    def filtern(self, f):
        self.funde.setze_filter(f)

    @Slot(int)
    def umschalten(self, nr):
        self.funde.umschalten(nr)

    @Slot(bool)
    def alleWaehlen(self, an):
        self.funde.alle_waehlen(an)

    @Slot()
    def retten(self):
        dateien = self.funde.gewaehlte()
        if not dateien or self._speichert:
            return
        ziel = self._zielordner()
        self._speichert = True
        self.changed.emit()

        def lauf():
            n = kern.retten(dateien, ziel)
            def fertig():
                self._speichert = False
                self._gespeichert = tr("{n} Dateien gespeichert in {o}", n=n, o=ziel)
                self.changed.emit()
            QTimer.singleShot(0, self, fertig)
        threading.Thread(target=lauf, daemon=True).start()

    @Slot()
    def zielOeffnen(self):
        from PySide6.QtGui import QDesktopServices
        QDesktopServices.openUrl(QUrl.fromLocalFile(self._zielordner()))

    @Slot()
    def arbeitLoeschen(self):
        """Kopie der Karte und Funde löschen (die geretteten Bilder bleiben)."""
        if self._arbeit and self._arbeit.exists() and self._phase in ("fertig", "wahl"):
            shutil.rmtree(self._arbeit, ignore_errors=True)
            self._gespeichert = tr("Arbeitsdateien gelöscht.")
            self.funde.leeren()
            self._phase = "wahl"
            self.changed.emit()


def self_stellen(s):
    return s._karte.get("stellen", 0)
