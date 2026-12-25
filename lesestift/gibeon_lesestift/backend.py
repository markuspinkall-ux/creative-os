"""Lesestift – Verbindung zwischen QML, Katalog und Stift."""
import os
import shutil
import tempfile
import time
from pathlib import Path

from PySide6.QtCore import Property, QObject, QStandardPaths, QTimer, QUrl, Signal, Slot
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest

from . import kern

try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS: deutsch
    def tr(t):
        return t

KINDERKONTO = bool(os.environ.get("GIBEON_KINDERKONTO"))
CACHE = Path(os.environ.get("GIBEON_LESESTIFT_CACHE")
             or QStandardPaths.writableLocation(QStandardPaths.StandardLocation.CacheLocation) or "/tmp/lesestift")
KATALOG_ALT = 7 * 24 * 3600   # nach einer Woche neu laden


def _groesse(n):
    if n >= 2**30:
        return f"{n / 2**30:.1f} GB".replace(".", ",")
    return f"{n // 2**20} MB"


def _eintrag(p, stift):
    return {"pid": p.pid, "titel": p.titel, "bereich": p.bereich, "farbe": p.farbe,
            "zustand": kern.zustand(p, stift), "buchstabe": (p.titel[:1] or "?").upper()}


class Lesestift(QObject):
    changed = Signal()
    toast = Signal(str)

    def __init__(self, katalog_url=None, parent=None):
        super().__init__(parent)
        self._url = katalog_url or os.environ.get("GIBEON_LESESTIFT_KATALOG", kern.KATALOG_URL)
        self._net = QNetworkAccessManager(self)
        self._katalog = {}
        self._laden = False
        self._fehler = ""
        self._stift = ""
        self._inhalt = []
        self._suche = ""
        self._bereich = ""
        self._queue = []          # Produkt-IDs, die noch auf den Stift sollen
        self._aktiv = 0           # Produkt-ID, die gerade lädt
        self._fortschritt = 0.0
        self._reply = None
        CACHE.mkdir(parents=True, exist_ok=True)
        self._katalog_aus_cache()
        self._scan = QTimer(self, interval=2000, timeout=self._stift_suchen)
        self._scan.start()
        QTimer.singleShot(0, self._stift_suchen)
        QTimer.singleShot(0, self.katalogLaden)

    # ---- Katalog ----------------------------------------------------------------------------
    def _katalog_datei(self):
        return CACHE / "katalog.csv"

    def _katalog_aus_cache(self):
        try:
            self._katalog = kern.katalog_lesen(self._katalog_datei().read_bytes())
        except OSError:
            self._katalog = {}

    @Slot()
    def katalogLaden(self, erzwingen=False):
        f = self._katalog_datei()
        if not erzwingen and self._katalog and f.exists() and time.time() - f.stat().st_mtime < KATALOG_ALT:
            return
        if self._laden:
            return
        self._laden = True
        self._fehler = ""
        self.changed.emit()
        r = self._net.get(QNetworkRequest(QUrl(self._url)))
        r.finished.connect(lambda: self._katalog_da(r))

    def _katalog_da(self, r):
        self._laden = False
        if r.error() == QNetworkReply.NetworkError.NoError:
            daten = bytes(r.readAll().data())
            neu = kern.katalog_lesen(daten)
            if neu:
                self._katalog = neu
                try:
                    self._katalog_datei().write_bytes(daten)
                except OSError:
                    pass
            else:
                self._fehler = tr("Die Bücherliste ist leer – bitte später noch einmal versuchen.")
        elif not self._katalog:
            self._fehler = tr("Keine Internetverbindung – die Bücherliste lässt sich nicht laden.")
        r.deleteLater()
        self.changed.emit()

    # ---- Stift ------------------------------------------------------------------------------
    def _stift_suchen(self):
        fest = os.environ.get("GIBEON_LESESTIFT_STIFT")   # Tests/Vorschau: fester Ordner
        pfade = ([fest] if os.path.isdir(fest) else []) if fest else kern.stifte_finden()
        neu = pfade[0] if pfade else ""
        if neu != self._stift:
            if self._stift and not neu and self._aktiv:
                self._abbrechen()
            self._stift = neu
            if neu:
                self.toast.emit(tr("Stift erkannt"))
        inhalt = kern.stift_inhalt(self._stift) if self._stift else []
        if [(d.pid, d.version, d.pfad) for d in inhalt] != [(d.pid, d.version, d.pfad) for d in self._inhalt] \
                or neu != getattr(self, "_letzter", None):
            self._inhalt = inhalt
            self._letzter = neu
            self.changed.emit()

    def _frei(self):
        try:
            return shutil.disk_usage(self._stift).free
        except OSError:
            return 0

    # ---- Eigenschaften für QML -------------------------------------------------------------
    @Property(bool, notify=changed)
    def stiftDa(self):
        return bool(self._stift)

    @Property(bool, notify=changed)
    def kinder(self):
        return KINDERKONTO

    @Property(bool, notify=changed)
    def laedt(self):
        return self._laden

    @Property(str, notify=changed)
    def fehler(self):
        return self._fehler

    @Property(int, notify=changed)
    def katalogAnzahl(self):
        return len(self._katalog)

    @Property(str, notify=changed)
    def freiText(self):
        if not self._stift:
            return ""
        try:
            u = shutil.disk_usage(self._stift)
        except OSError:
            return ""
        return tr("%1 von %2 frei").replace("%1", _groesse(u.free)).replace("%2", _groesse(u.total))

    @Property(float, notify=changed)
    def belegt(self):
        try:
            u = shutil.disk_usage(self._stift)
            return u.used / u.total if u.total else 0.0
        except OSError:
            return 0.0

    @Property("QVariantList", notify=changed)
    def aufDemStift(self):
        out = []
        for d in self._inhalt:
            p = self._katalog.get(d.pid)
            if p:
                e = _eintrag(p, self._inhalt)
            else:
                titel = kern.titel_aus_name(os.path.basename(d.pfad))
                e = {"pid": d.pid, "titel": titel, "bereich": kern.bereich_von(titel),
                     "farbe": kern.FARBEN[d.pid % len(kern.FARBEN)], "zustand": "aktuell",
                     "buchstabe": (titel[:1] or "?").upper()}
            e["mb"] = max(1, round(d.groesse / 2**20))
            out.append(e)
        out.sort(key=lambda e: e["titel"].lower())
        return out

    @Property(int, notify=changed)
    def updates(self):
        return sum(1 for e in self.aufDemStift if e["zustand"] == "neuer")

    @Property(str, notify=changed)
    def suche(self):
        return self._suche

    @suche.setter
    def suche(self, t):
        if t != self._suche:
            self._suche = t
            self.changed.emit()

    @Property(str, notify=changed)
    def bereich(self):
        return self._bereich

    @bereich.setter
    def bereich(self, b):
        if b != self._bereich:
            self._bereich = b
            self.changed.emit()

    @Property("QVariantList", notify=changed)
    def bereiche(self):
        return [{"key": "", "label": tr("Alles")}] + [{"key": k, "label": tr(l)} for k, l, _ in kern.BEREICHE]

    @Property("QVariantList", notify=changed)
    def treffer(self):
        return [_eintrag(p, self._inhalt) for p in kern.suchen(self._katalog, self._suche, self._bereich, 120)]

    @Property(int, notify=changed)
    def aktiv(self):
        return self._aktiv

    @Property(float, notify=changed)
    def fortschritt(self):
        return self._fortschritt

    @Property("QVariantList", notify=changed)
    def warteschlange(self):
        return list(self._queue)

    # ---- Aktionen ---------------------------------------------------------------------------
    @Slot(int)
    def aktivieren(self, pid):
        """Buch/Spiel auf den Stift laden (oder auf die neue Version bringen)."""
        if not self._stift:
            self.toast.emit(tr("Steck zuerst den Stift an und schalte ihn ein."))
            return
        if pid not in self._katalog or pid == self._aktiv or pid in self._queue:
            return
        self._queue.append(pid)
        self.changed.emit()
        self._weiter()

    @Slot()
    def alleAktualisieren(self):
        for e in self.aufDemStift:
            if e["zustand"] == "neuer":
                self.aktivieren(e["pid"])

    @Slot(int)
    def entfernen(self, pid):
        """Vom Stift löschen – nur für Erwachsene (im Kinderkonto ausgeblendet)."""
        if KINDERKONTO:
            return
        for d in self._inhalt:
            if d.pid == pid:
                try:
                    os.remove(d.pfad)
                    os.sync()
                    self.toast.emit(tr("Vom Stift gelöscht"))
                except OSError as exc:
                    self.toast.emit(tr("Löschen ging nicht: %1").replace("%1", exc.strerror or str(exc)))
        self._stift_suchen()

    def _weiter(self):
        if self._aktiv or not self._queue:
            return
        pid = self._queue.pop(0)
        p = self._katalog.get(pid)
        if not p:
            return self._weiter()
        self._aktiv = pid
        self._fortschritt = 0.0
        self._tmp = tempfile.NamedTemporaryFile(dir=CACHE, suffix=".gme", delete=False)
        req = QNetworkRequest(QUrl(p.url))
        req.setAttribute(QNetworkRequest.Attribute.RedirectPolicyAttribute,
                         QNetworkRequest.RedirectPolicy.NoLessSafeRedirectPolicy)
        self._reply = self._net.get(req)
        self._reply.readyRead.connect(self._daten)
        self._reply.downloadProgress.connect(self._prozent)
        self._reply.finished.connect(self._fertig)
        self.changed.emit()

    def _daten(self):
        if self._reply is not None:
            self._tmp.write(bytes(self._reply.readAll().data()))

    def _prozent(self, da, gesamt):
        if gesamt > 0:
            self._fortschritt = da / gesamt * 0.9
            self.changed.emit()
            if gesamt > self._frei() + self._alte_groesse(self._aktiv):
                self.toast.emit(tr("Auf dem Stift ist nicht genug Platz.")
                                + (" " + tr("Frag Mama oder Papa.") if KINDERKONTO else ""))
                self._abbrechen()

    def _alte_groesse(self, pid):
        return sum(d.groesse for d in self._inhalt if d.pid == pid)

    def _abbrechen(self):
        r, self._reply = self._reply, None
        if r is not None:
            for sig in (r.readyRead, r.downloadProgress, r.finished):
                try:
                    sig.disconnect()
                except (RuntimeError, TypeError):
                    pass
            r.abort()
            r.deleteLater()
        self._tmp_weg()
        self._aktiv = 0
        self._queue.clear()
        self.changed.emit()

    def _tmp_weg(self):
        t = getattr(self, "_tmp", None)
        if t is not None:
            try:
                t.close()
                os.remove(t.name)
            except OSError:
                pass
            self._tmp = None

    def _fertig(self):
        r, self._reply = self._reply, None
        if r is None:
            return
        pid, p = self._aktiv, self._katalog.get(self._aktiv)
        ok = r.error() == QNetworkReply.NetworkError.NoError
        if ok:
            self._tmp.write(bytes(r.readAll().data()))
        r.deleteLater()
        self._tmp.close()
        try:
            if not ok:
                raise OSError(tr("Download fehlgeschlagen"))
            kopf = kern.gme_kopf(self._tmp.name)
            if not kopf:
                raise OSError(tr("Die Datei ist kein Stift-Inhalt"))
            self._fortschritt = 0.95
            self.changed.emit()
            self._auf_stift(p, self._tmp.name)
            self.toast.emit(tr("„%1“ ist jetzt auf dem Stift.").replace("%1", p.titel))
        except OSError as exc:
            self.toast.emit(tr("„%1“ ging nicht: %2").replace("%1", p.titel if p else str(pid))
                            .replace("%2", getattr(exc, "strerror", None) or str(exc)))
        finally:
            self._tmp_weg()
            self._aktiv = 0
            self._fortschritt = 0.0
            self._stift_suchen()
            self.changed.emit()
            QTimer.singleShot(0, self._weiter)

    def _auf_stift(self, p, quelle):
        """Erst als Zwischendatei auf den Stift, dann alte Version weg und umbenennen – so liegt nie
        eine halbe Datei unter dem richtigen Namen auf dem Stift."""
        ziel = os.path.join(self._stift, kern.sicherer_dateiname(p.datei))
        zwischen = os.path.join(self._stift, ".lesestift.tmp")
        shutil.copyfile(quelle, zwischen)
        with open(zwischen, "rb+") as f:
            os.fsync(f.fileno())
        for d in self._inhalt:
            if d.pid == p.pid and os.path.abspath(d.pfad) != os.path.abspath(ziel):
                try:
                    os.remove(d.pfad)
                except OSError:
                    pass
        os.replace(zwischen, ziel)
        os.sync()
