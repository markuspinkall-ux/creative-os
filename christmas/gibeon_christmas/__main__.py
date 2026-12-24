"""Christmas Songs – klassische Weihnachtslieder im Vollbild über alle Monitore, vor einem
verschneiten Dorf mit dem Schneefall von Gibeon OS.

  gibeon-christmas                 starten (Esc beendet)
  gibeon-christmas --installieren  ins Startmenü des eigenen Kontos legen (nur für dieses Konto)
  gibeon-christmas --entfernen     wieder aus dem Startmenü nehmen
  gibeon-christmas --selftest      Oberfläche laden und beenden (beim Bauen)

Aufnahmen: freie Aufnahmen von Wikimedia Commons (gemeinfrei, CC0, CC BY, CC BY-SA). Sie werden
beim ersten Start einmal geladen und liegen danach in ~/.local/share/gibeon-christmas.
"""
import json
import os
import shutil
import signal
import sys
import threading
import urllib.request
from pathlib import Path

from PySide6.QtCore import Property, QObject, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle

try:
    from . import lieder
except ImportError:                       # direkt gestartet
    import lieder  # type: ignore

HERE = Path(__file__).resolve().parent
DESKTOP = """[Desktop Entry]
Type=Application
Name=Christmas Songs
GenericName=Weihnachtslieder
Comment=Klassische Weihnachtslieder im Vollbild vor einem verschneiten Dorf
Exec=gibeon-christmas
Icon=gibeon-christmas
Terminal=false
Categories=AudioVideo;Audio;Player;
StartupWMClass=gibeon-christmas
"""


def datenordner():
    base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / "gibeon-christmas"


def startmenue_datei():
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "applications" / "gibeon-christmas.desktop"


def installieren():
    ziel = startmenue_datei()
    ziel.parent.mkdir(parents=True, exist_ok=True)
    ziel.write_text(DESKTOP, encoding="utf-8")
    print(f"Christmas Songs liegt jetzt im Startmenü (nur für dieses Konto): {ziel}")


def entfernen():
    startmenue_datei().unlink(missing_ok=True)
    print("Christmas Songs ist aus dem Startmenü entfernt (die geladenen Aufnahmen bleiben).")


class Laden(QObject):
    """Holt die freien Aufnahmen im Hintergrund von Wikimedia Commons."""
    fertig = Signal(str, "QVariant")      # Lied-ID, Eintrag (oder None bei Fehler)
    stand = Signal(str)

    def __init__(self, ordner, holen=None, parent=None):
        super().__init__(parent)
        self.ordner = ordner
        self._holen = holen or self._http
        self._warte = []
        self._lock = threading.Lock()
        self._laeuft = False

    @staticmethod
    def _http(url, ziel=None):
        req = urllib.request.Request(url, headers={"User-Agent": lieder.USER_AGENT})
        with urllib.request.urlopen(req, timeout=30) as r:
            if ziel is None:
                return r.read()
            with open(ziel, "wb") as f:
                shutil.copyfileobj(r, f, 1 << 16)
        return None

    def auftrag(self, lied_id, ueberspringen=()):
        with self._lock:
            self._warte.append((lied_id, tuple(ueberspringen)))
            if self._laeuft:
                return
            self._laeuft = True
        threading.Thread(target=self._arbeiten, daemon=True).start()

    def _arbeiten(self):
        while True:
            with self._lock:
                if not self._warte:
                    self._laeuft = False
                    return
                lied_id, ueberspringen = self._warte.pop(0)
            try:
                self.fertig.emit(lied_id, self.eins(lied_id, ueberspringen))
            except Exception as e:  # noqa: BLE001 – Netz, Commons, Platte: das Lied bleibt einfach ohne Aufnahme
                print(f"Christmas Songs: {lied_id} nicht geladen: {e}", file=sys.stderr)
                self.fertig.emit(lied_id, None)

    def eins(self, lied_id, ueberspringen=()):
        lied = lieder.lied_nach_id(lied_id)
        alle = []
        for begriff in lied[3]:
            alle += lieder.kandidaten(self._holen(lieder.such_url(begriff)), lied)
        alle.sort(key=lambda k: (-k["punkte"], -k["groesse"]))
        gesehen, liste = set(), []
        for k in alle:
            if k["url"] not in gesehen:
                gesehen.add(k["url"])
                liste.append(k)
        frei = [k for k in liste if k["url"] not in ueberspringen]
        if not frei:
            return None
        k = frei[0]
        self.ordner.mkdir(parents=True, exist_ok=True)
        ziel = self.ordner / f"{lied_id}.{lieder.endung(k)}"
        tmp = ziel.with_suffix(ziel.suffix + ".teil")
        self.stand.emit(lied[1])
        self._holen(k["url"], tmp)
        for alt in self.ordner.glob(f"{lied_id}.*"):
            if alt != tmp:
                alt.unlink(missing_ok=True)
        tmp.replace(ziel)
        return dict(k, datei=str(ziel), anzahl=len(liste))


class Songs(QObject):
    changed = Signal()
    positionChanged = Signal()

    def __init__(self, selftest=False, holen=None, parent=None):
        super().__init__(parent)
        self._ordner = datenordner()
        self._meta_datei = self._ordner / "aufnahmen.json"
        self._meta = self._lade_meta()
        self._aktuell = 0
        self._spielt = False
        self._laedt = set()
        self._status = ""
        self._schnee = True
        self._vorher = {}
        self._player = None
        self._pos, self._dauer = 0, 0
        self.laden = Laden(self._ordner / "aufnahmen", holen, self)
        self.laden.fertig.connect(self._geladen)
        self.laden.stand.connect(lambda t: self._set_status(f"Lade „{t}“ …"))
        if not selftest:
            self._player_bauen()
            for l in lieder.LIEDER:
                if not self._bereit(l[0]):
                    self._laedt.add(l[0])
                    self.laden.auftrag(l[0])
            self._status_auffrischen()

    # ---- Zustand ---------------------------------------------------------------------------
    def _lade_meta(self):
        try:
            data = json.loads(self._meta_datei.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    def _speichern(self):
        try:
            self._ordner.mkdir(parents=True, exist_ok=True)
            tmp = self._meta_datei.with_suffix(".tmp")
            tmp.write_text(json.dumps(self._meta, ensure_ascii=False, indent=1), encoding="utf-8")
            tmp.replace(self._meta_datei)
        except OSError as e:
            print(f"Christmas Songs: Liste nicht gespeichert: {e}", file=sys.stderr)

    def _bereit(self, lied_id):
        e = self._meta.get(lied_id)
        return bool(e and e.get("datei") and Path(e["datei"]).exists())

    def _set_status(self, text):
        self._status = text
        self.changed.emit()

    def _status_auffrischen(self):
        fertig = sum(1 for l in lieder.LIEDER if self._bereit(l[0]))
        if self._laedt:
            self._status = f"Aufnahmen werden geladen … {fertig} von {len(lieder.LIEDER)}"
        elif fertig < len(lieder.LIEDER):
            self._status = f"{len(lieder.LIEDER) - fertig} Lieder ohne freie Aufnahme (keine Verbindung?)"
        else:
            self._status = ""
        self.changed.emit()

    def _geladen(self, lied_id, eintrag):
        self._laedt.discard(lied_id)
        vorher = self._vorher.pop(lied_id, None)
        if not eintrag and vorher and vorher.get("datei"):
            self._meta[lied_id] = vorher                 # keine weitere Aufnahme: die bisherige behalten
            self._speichern()
            self._quelle_setzen(start=True)
            self._set_status(f"Für „{lieder.lied_nach_id(lied_id)[1]}“ gibt es keine weitere freie Aufnahme")
            return
        if eintrag:
            alt = self._meta.get(lied_id) or {}
            eintrag["uebersprungen"] = alt.get("uebersprungen", [])
            self._meta[lied_id] = eintrag
            self._speichern()
            if lied_id == self._lied()[0] and (self._spielt or self._player and not self._player.source().isValid()):
                self._quelle_setzen(start=self._spielt or not self._erstes_mal_gespielt)
        self._status_auffrischen()

    _erstes_mal_gespielt = False

    def _lied(self):
        return lieder.LIEDER[self._aktuell]

    # ---- Abspielen -------------------------------------------------------------------------
    def _player_bauen(self):
        try:
            from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
        except ImportError as e:
            print(f"Christmas Songs: kein Qt Multimedia ({e})", file=sys.stderr)
            return
        self._player = QMediaPlayer(self)
        self._audio = QAudioOutput(self)
        self._audio.setVolume(0.8)
        self._player.setAudioOutput(self._audio)
        self._player.positionChanged.connect(self._pos_neu)
        self._player.durationChanged.connect(self._dauer_neu)
        self._player.mediaStatusChanged.connect(self._medienstatus)
        self._player.playbackStateChanged.connect(self._abspielstatus)
        QTimer.singleShot(1200, self._autostart)

    def _autostart(self):
        if self._bereit(self._lied()[0]) and not self._erstes_mal_gespielt:
            self._quelle_setzen(start=True)

    def _quelle_setzen(self, start=True):
        if not self._player:
            return
        e = self._meta.get(self._lied()[0])
        if not e or not self._bereit(self._lied()[0]):
            self._player.stop()
            self._player.setSource(QUrl())
            self._spielt = False
            self.changed.emit()
            return
        self._player.setSource(QUrl.fromLocalFile(e["datei"]))
        if start:
            self._erstes_mal_gespielt = True
            self._player.play()
        self.changed.emit()

    def _pos_neu(self, p):
        self._pos = int(p)
        self.positionChanged.emit()

    def _dauer_neu(self, d):
        self._dauer = int(d)
        self.positionChanged.emit()

    def _medienstatus(self, status):
        from PySide6.QtMultimedia import QMediaPlayer
        if status == QMediaPlayer.MediaStatus.EndOfMedia:
            self._naechstes(1, start=True)
        elif status == QMediaPlayer.MediaStatus.InvalidMedia:
            self._set_status(f"„{self._lied()[1]}“ lässt sich nicht abspielen – „Andere Aufnahme“ probieren")

    def _abspielstatus(self, state):
        from PySide6.QtMultimedia import QMediaPlayer
        spielt = state == QMediaPlayer.PlaybackState.PlayingState
        if spielt != self._spielt:
            self._spielt = spielt
            self.changed.emit()

    def _naechstes(self, schritt, start=True):
        n = len(lieder.LIEDER)
        for i in range(1, n + 1):          # nächstes Lied mit Aufnahme
            k = (self._aktuell + schritt * i) % n
            if self._bereit(lieder.LIEDER[k][0]):
                self._aktuell = k
                break
        else:
            self._aktuell = (self._aktuell + schritt) % n
        self._pos = 0
        self._quelle_setzen(start)

    @Slot(int)
    def waehlen(self, i):
        if 0 <= i < len(lieder.LIEDER):
            self._aktuell = i
            self._pos = 0
            self._quelle_setzen(True)

    @Slot()
    def umschalten(self):
        if not self._player:
            return
        if self._spielt:
            self._player.pause()
        elif self._player.source().isValid():
            self._erstes_mal_gespielt = True
            self._player.play()
        else:
            self._quelle_setzen(True)

    @Slot()
    def weiter(self):
        self._naechstes(1, start=self._spielt or True)

    @Slot()
    def zurueck(self):
        if self._player and self._pos > 4000:
            self._player.setPosition(0)
            return
        self._naechstes(-1, start=True)

    @Slot(float)
    def springen(self, anteil):
        if self._player and self._dauer > 0:
            self._player.setPosition(int(max(0.0, min(1.0, anteil)) * self._dauer))

    @Slot()
    def andereAufnahme(self):
        """Die nächste freie Aufnahme dieses Liedes laden (die jetzige wird übersprungen)."""
        lied_id = self._lied()[0]
        e = self._meta.get(lied_id) or {}
        weg = list(e.get("uebersprungen", []))
        if e.get("url"):
            weg.append(e["url"])
        self._vorher[lied_id] = e
        self._meta[lied_id] = {"uebersprungen": weg}
        if self._player:
            self._player.stop()
            self._player.setSource(QUrl())
        self._laedt.add(lied_id)
        self.laden.auftrag(lied_id, weg)
        self._status_auffrischen()

    @Slot(int, int, result="QVariant")
    def rollen(self, anzahl, index):
        return lieder.rollen(anzahl, index)

    @Slot()
    def schneeUmschalten(self):
        self._schnee = not self._schnee
        self.changed.emit()

    @Slot()
    def beenden(self):
        if self._player:
            self._player.stop()
        QGuiApplication.quit()

    # ---- für die Oberfläche ------------------------------------------------------------------
    def _liste(self):
        return [{"nr": i + 1, "titel": l[1], "herkunft": l[2], "bereit": self._bereit(l[0]),
                 "laedt": l[0] in self._laedt} for i, l in enumerate(lieder.LIEDER)]

    def _aufnahme(self):
        e = self._meta.get(self._lied()[0]) or {}
        if not self._bereit(self._lied()[0]):
            return "Aufnahme wird geladen …" if self._lied()[0] in self._laedt else "Noch keine freie Aufnahme"
        return f"Aufnahme: {e.get('kuenstler', 'unbekannt')} · {e.get('lizenz', '')} · Wikimedia Commons"

    liste = Property("QVariantList", _liste, notify=changed)
    aktuell = Property(int, lambda self: self._aktuell, notify=changed)
    titel = Property(str, lambda self: self._lied()[1], notify=changed)
    herkunft = Property(str, lambda self: self._lied()[2], notify=changed)
    liedtext = Property(str, lambda self: self._lied()[5], notify=changed)
    aufnahme = Property(str, _aufnahme, notify=changed)
    spielt = Property(bool, lambda self: self._spielt, notify=changed)
    status = Property(str, lambda self: self._status, notify=changed)
    schnee = Property(bool, lambda self: self._schnee, notify=changed)
    andereMoeglich = Property(bool, lambda self: (self._meta.get(self._lied()[0]) or {}).get("anzahl", 0) > 1, notify=changed)
    position = Property(int, lambda self: self._pos, notify=positionChanged)
    dauer = Property(int, lambda self: self._dauer, notify=positionChanged)


def fenster_oeffnen(engine, app, zeigen=True):
    """Ein Vollbild-Fenster je Monitor, von links nach rechts – direkt auf seinen Monitor gesetzt
    (unter Wayland muss der Monitor feststehen, bevor das Fenster zum ersten Mal gezeigt wird)."""
    from PySide6.QtQml import QQmlComponent
    bildschirme = sorted(app.screens(), key=lambda b: (b.geometry().x(), b.geometry().y()))
    if not bildschirme:
        print("Christmas Songs: kein Bildschirm gefunden", file=sys.stderr)
        return []
    links = bildschirme[0].geometry().x()
    gesamt = sum(b.geometry().width() for b in bildschirme)
    # Das Dorf liegt auf allen Monitoren gleich hoch und gleich groß (Maß: der niedrigste Monitor);
    # ein höherer Monitor (z. B. hochkant) zeigt darüber einfach mehr Sternenhimmel.
    referenz = min(b.geometry().height() for b in bildschirme)
    komp = QQmlComponent(engine, QUrl.fromLocalFile(str(HERE / "qml" / "Bildschirm.qml")))
    if komp.isError():
        for f in komp.errors():
            print("Christmas Songs:", f.toString(), file=sys.stderr)
        return []
    fenster = []
    for i, b in enumerate(bildschirme):
        g = b.geometry()
        w = komp.createWithInitialProperties({"nr": i, "anzahl": len(bildschirme), "versatz": g.x() - links,
                                              "panoramaBreite": gesamt, "referenzHoehe": referenz})
        if w is None:
            for f in komp.errors():
                print("Christmas Songs:", f.toString(), file=sys.stderr)
            return []
        w.setScreen(b)
        w.setGeometry(g)
        if zeigen:
            w.showFullScreen()
        fenster.append(w)
    print(f"Christmas Songs: {len(fenster)} Fenster geöffnet "
          f"({', '.join(f'{b.name()} {b.geometry().width()}×{b.geometry().height()}' for b in bildschirme)})")
    return fenster


def alte_instanz_beenden():
    """Läuft Christmas Songs schon (womöglich unsichtbar), wird es beendet – es gibt immer nur eins."""
    laufzeit = Path(os.environ.get("XDG_RUNTIME_DIR") or "/tmp")
    pid_datei = laufzeit / "gibeon-christmas.pid"
    try:
        alt = int(pid_datei.read_text().strip())
    except (OSError, ValueError):
        alt = 0
    if alt and alt != os.getpid():
        try:
            if "gibeon_christmas" in Path(f"/proc/{alt}/cmdline").read_bytes().decode(errors="ignore"):
                os.kill(alt, signal.SIGTERM)
                for _ in range(30):                     # bis zu 3 s warten
                    if not Path(f"/proc/{alt}").exists():
                        break
                    import time
                    time.sleep(0.1)
                else:
                    os.kill(alt, signal.SIGKILL)
        except (OSError, ProcessLookupError):
            pass
    try:
        pid_datei.write_text(str(os.getpid()))
    except OSError:
        pass


def main():
    args = sys.argv[1:]
    if "--installieren" in args:
        installieren()
        return 0
    if "--entfernen" in args:
        entfernen()
        return 0
    selftest = "--selftest" in args
    if not selftest:
        alte_instanz_beenden()
    QQuickStyle.setStyle("Basic")
    app = QGuiApplication([sys.argv[0]] + [a for a in args if not a.startswith("--")])
    app.setApplicationName("Christmas Songs")
    app.setOrganizationName("Gibeon OS")
    app.setDesktopFileName("gibeon-christmas")
    app.setWindowIcon(QIcon.fromTheme("gibeon-christmas"))

    engine = QQmlApplicationEngine()
    for d in (HERE.parent.parent / "shell" / "creative_shell" / "qml", Path("/usr/lib/creative-shell/creative_shell/qml")):
        if (d / "Creative" / "qmldir").exists():
            engine.addImportPath(str(d))
            break
    else:
        print("gibeon-christmas: Gibeon-Design nicht gefunden (Shell installiert?)")
        return 1
    songs = Songs(selftest)
    engine.rootContext().setContextProperty("songs", songs)
    engine.rootContext().setContextProperty("dorfBild", QUrl.fromLocalFile(str(HERE / "weihnachtsdorf.jpg")))
    fenster = fenster_oeffnen(engine, app, zeigen=not selftest)
    if not fenster:
        return 1
    if selftest:
        print("Christmas Songs: Oberfläche ok")
        return 0
    signal.signal(signal.SIGINT, lambda *_: app.quit())
    signal.signal(signal.SIGTERM, lambda *_: app.quit())
    ticker = QTimer()
    ticker.start(300)
    ticker.timeout.connect(lambda: None)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
