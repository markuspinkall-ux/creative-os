"""Gibeon – der Sprachassistent von Gibeon OS. Rechtsklick auf den Startknopf schaltet ihn ein und aus.

Alles läuft auf dem eigenen PC:
- Mikrofon: pw-record (16 kHz, mono). Sprachpausen erkennt Gibeon selbst (Lautstärke gegen Grundrauschen).
- Spracherkennung: faster-whisper (MIT) mit dem Modell „small“ aus /var/lib/creative-ki/sprache – auf dem
  Prozessor, über CTranslate2 (liegt für den Übersetzer schon im System).
- Verstehen: assistent_logik (Weckwort „Gibeon“, Befehle, Termine). Alles andere beantwortet Qwen 4
  (dasselbe geladene Modell wie Widget und Programm).
- Sprechen: Piper mit einer Frauenstimme (Kerstin, sonst Ramona/Eva).

Zustände (für den Ring am Startknopf): aus · einrichten · laedt · zuhoeren · denkt · spricht
"""
# Gibeon spricht (vorerst) nur Deutsch – Spracherkennung und Stimme sind deutsch. Darum werden die
# gesprochenen Sätze bewusst nicht übersetzt.
def _de(text, **values):  # noqa: E302
    return text.format(**values) if values else text

import datetime as dt
import os
import queue
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

from PySide6.QtCore import Property, QObject, QStandardPaths, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices

from . import assistent_logik as logik
from . import config, speicher, termine
from .mainthread import post
from .stimme import SETUP, Sprecher, Zerleger, saetze, stimme_datei, vorlesbar

SPRACHE = Path(os.environ.get("CREATIVE_KI_SPRACHE", "/var/lib/creative-ki/sprache")) / "faster-whisper-small"
VENDOR = [Path("/usr/lib/gibeon-assistent/vendor"), Path("/usr/lib/gibeon-uebersetzer/vendor"),
          Path("/usr/lib/gibeon-assistent/stubs")]
FRAUEN = ("kerstin", "ramona", "eva")
RATE = 16000
BLOCK = 480                      # 30 ms
RUHE_S = 60.0                    # so lange still → Spracherkennung (rund 1 GB) schläft, bis wieder jemand spricht
NACHFRAGE_S = 8.0                # so lange darf man nach einer Antwort ohne „Gibeon“ weiterreden
HINWEIS = _de("Gibeon, öffne YouTube. Gibeon, wer ist Bruce Willis? Gibeon, trag am Samstag um 14 Uhr Zahnarzt ein.")


def _vendor_pfade():
    for p in VENDOR:
        if p.is_dir() and str(p) not in sys.path:
            sys.path.append(str(p))


def erkennung_da():
    return all((SPRACHE / n).is_file() for n in ("model.bin", "config.json", "tokenizer.json", "vocabulary.txt"))


def aufnahme_befehle():
    """Mögliche Wege zum Mikrofon (16 kHz, mono, 16 Bit, roh nach stdout) – in dieser Reihenfolge probieren.
    pw-record braucht --raw, sonst schreibt es eine Audiodatei statt rohen Daten."""
    kand = []
    if shutil.which("pw-record"):
        kand.append(["pw-record", "--raw", "--rate", str(RATE), "--channels", "1", "--format", "s16", "-"])
    if shutil.which("parec"):
        kand.append(["parec", "--raw", "--format=s16le", f"--rate={RATE}", "--channels=1"])
    if shutil.which("arecord"):
        kand.append(["arecord", "-q", "-t", "raw", "-f", "S16_LE", "-r", str(RATE), "-c", "1"])
    return kand


def aufnahme_befehl():
    k = aufnahme_befehle()
    return k[0] if k else None


def lies_genau(strom, n):
    """Genau n Bytes lesen – eine Pipe liefert oft weniger auf einmal. b"" erst am echten Ende."""
    teile, rest = [], n
    while rest > 0:
        stueck = strom.read(rest)
        if not stueck:
            return b""
        teile.append(stueck)
        rest -= len(stueck)
    return b"".join(teile)


def mikrofon_starten(befehle=None, warten=2.5):
    """Startet den ersten Aufnahmeweg, der wirklich Daten liefert → (Prozess, erster Block, Fehlertext)."""
    import select
    fehler = []
    for cmd in (befehle if befehle is not None else aufnahme_befehle()):
        try:
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=0)
        except OSError as exc:
            fehler.append(f"{cmd[0]}: {exc}")
            continue
        bereit, _, _ = select.select([proc.stdout], [], [], warten)
        erster = lies_genau(proc.stdout, BLOCK * 2) if bereit else b""
        if erster:
            # Fehlerausgabe weiter leeren, damit das Programm nie an einer vollen Pipe hängt
            threading.Thread(target=lambda p=proc: p.stderr.read(), daemon=True).start()
            return proc, erster, ""
        try:
            proc.kill()
            _, err = proc.communicate(timeout=2)
        except (OSError, subprocess.SubprocessError):
            err = b""
        zeile = (err or b"").decode("utf-8", "replace").strip().splitlines()
        fehler.append(f"{cmd[0]}: {zeile[-1] if zeile else 'keine Daten'}")
    return None, b"", "; ".join(fehler) or "kein Aufnahmeprogramm gefunden"


class Segmentierer:
    """Teilt den Mikrofonstrom in Äußerungen: Sprache = deutlich lauter als das Grundrauschen.
    füttern(rms, block) → fertige Äußerung (Liste von Blöcken) oder None."""

    def __init__(self, ruhe_ms=750, min_ms=350, max_ms=14000):
        self.rauschen = 300.0
        self.ruhe_bloecke = ruhe_ms // 30
        self.min_bloecke = min_ms // 30
        self.max_bloecke = max_ms // 30
        self.vorlauf = []
        self.laeuft = []
        self.stille = 0
        self.laut = 0
        self.sprache = 0                 # laute Blöcke in der laufenden Äußerung

    def schwelle(self):
        return max(self.rauschen * 2.6, 380.0)

    def fuettern(self, rms, block):
        sprache = rms > self.schwelle()
        if not self.laeuft:
            if not sprache:
                self.rauschen = 0.97 * self.rauschen + 0.03 * rms        # Grundrauschen nachführen
            self.vorlauf = (self.vorlauf + [block])[-10:]                  # 300 ms vor dem ersten Wort behalten
            self.laut = self.laut + 1 if sprache else 0
            if self.laut >= 3:
                self.laeuft, self.vorlauf, self.stille, self.sprache = list(self.vorlauf), [], 0, 3
            return None
        self.laeuft.append(block)
        self.stille = 0 if sprache else self.stille + 1
        self.sprache += 1 if sprache else 0
        if self.stille >= self.ruhe_bloecke or len(self.laeuft) >= self.max_bloecke:
            fertig, self.laeuft, self.laut = self.laeuft, [], 0
            if self.sprache >= self.min_bloecke:     # kurzes Klacken oder Husten ist keine Äußerung
                return fertig
        return None


class GibeonSprecher(Sprecher):
    """Eigene Stimme für Gibeon (Frauenstimme), unabhängig von der Vorlese-Stimme des KI-Helfers;
    liest immer vor."""

    def _stimme(self):
        wunsch = config.load()["desktopExtras"].get("gibeonStimme")
        for k in ([wunsch] if wunsch else []) + list(FRAUEN):
            if k in self._liste and stimme_datei(self._liste[k]):
                return k
        return ""

    def dazu(self, stueck):
        self.sag(self._zerleger.dazu(stueck))

    def ende(self):
        self.sag(self._zerleger.ende())
        self._zerleger = Zerleger()


class GibeonAssistent(QObject):
    changed = Signal()
    _gehoert = Signal(str)
    _antwortStueck = Signal(str)
    _antwortFertig = Signal(str)
    _pegelSig = Signal(float)
    _modellBereit = Signal(str)
    _setupZeile = Signal(str)
    _setupEnde = Signal(int)

    def __init__(self, ki, kalender=None, apps=None, laufwerke=None, starte_app=None, parent=None):
        super().__init__(parent)
        self._starte_app = starte_app     # desktop_id → startet die App wie das Startmenü
        self._ki = ki
        self._kalender = kalender
        self._apps = apps                 # Funktion → [(name, desktop_id, stichwörter)]
        self._laufwerke = laufwerke       # Funktion → [(name, pfad)]
        self._zustand = "aus"
        self._frage = ""
        self._antwort = ""
        self._hinweis = ""
        self._pegel = 0.0
        self._fortschritt = -1
        self._nachfrage_bis = 0.0
        self._rueckfrage = None
        self._verlauf = []
        self._denkt = False
        self._aus_nach_sprechen = False
        self._mic = None
        self._hoeren = threading.Event()
        self._abbruch = threading.Event()
        self._warteschlange = queue.Queue()
        self._modell = None
        self._modell_lock = threading.Lock()
        self._zuletzt_gehoert = time.monotonic()
        self._setup = None
        self._sprecher = GibeonSprecher()
        self._sprecher.changed.connect(self._sprecher_geaendert)
        self._gehoert.connect(self._verarbeite)
        self._antwortStueck.connect(self._stueck)
        self._antwortFertig.connect(self._fertig)
        self._pegelSig.connect(self._setze_pegel)
        self._modellBereit.connect(self._modell_fertig)
        self._setupZeile.connect(self._setup_zeile)
        self._setupEnde.connect(self._setup_ende)
        self._blase = QTimer(self)                     # Sprechblase nach einer Weile ausblenden
        self._blase.setSingleShot(True)
        self._blase.setInterval(12000)
        self._blase.timeout.connect(self._blase_weg)
        threading.Thread(target=self._erkenner, daemon=True).start()

    # ---- an/aus (Rechtsklick auf Start) ------------------------------------------------------
    @Slot()
    def umschalten(self):
        if self._zustand == "aus":
            self.einschalten()
        else:
            self.ausschalten()

    @Slot()
    def einschalten(self):
        if self._zustand != "aus":
            return
        if not erkennung_da() or not self._sprecher._stimme():
            self._einrichten()
            return
        if not aufnahme_befehle():
            self._setze("aus", hinweis=_de("Kein Mikrofon-Programm gefunden (pw-record)."))
            return
        self._setze("laedt", frage="", antwort="", hinweis=_de("Gibeon wird gestartet …"))
        threading.Thread(target=self._modell_laden, daemon=True).start()

    @Slot()
    def ausschalten(self):
        self._hoeren.clear()
        self._abbruch.set()
        mic, self._mic = self._mic, None
        if mic is not None and mic.poll() is None:
            mic.terminate()
        self._sprecher.stop()
        self._rueckfrage = None
        self._nachfrage_bis = 0.0
        self._modell = None                        # Speicher (rund 1 GB) wieder freigeben (ohne auf die Sperre zu warten)
        threading.Thread(target=speicher.freigeben, daemon=True).start()
        if self._setup is not None and self._setup.poll() is None:
            self._setup.terminate()
        self._setze("aus", frage="", antwort="", hinweis="")
        self._pegel = 0.0

    @Slot()
    def stop(self):
        """Klick auf „Stopp“ in der Sprechblase: nicht mehr sprechen, weiter zuhören."""
        self._abbruch.set()
        self._sprecher.stop()
        if self._zustand in ("spricht", "denkt"):
            self._setze("zuhoeren")

    @Slot()
    def ausblenden(self):
        self._frage, self._antwort, self._hinweis = "", "", ""
        self.changed.emit()

    # ---- Einrichten: Spracherkennung + Frauenstimme (ohne Passwort, polkit „ki.setup“) ---------------
    def _einrichten(self):
        schritte = []
        if not erkennung_da():
            schritte.append(["sprache"])
        if not self._sprecher._stimme():
            schritte.append(["stimme", "kerstin"])
        self._setze("einrichten", frage="", antwort="",
                    hinweis=_de("Gibeon wird eingerichtet: Spracherkennung und Stimme werden geladen (rund 550 MB) …"))
        self._fortschritt = 0

        def lauf():
            code = 0
            for nr, s in enumerate(schritte):
                argv = ([SETUP] if os.geteuid() == 0 else ["pkexec", SETUP]) + s
                try:
                    self._setup = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
                except OSError:
                    code = 127
                    break
                for zeile in self._setup.stdout:
                    post(self._setupZeile.emit, f"{nr}|{len(schritte)}|{zeile.rstrip()}")
                code = self._setup.wait()
                if code != 0:
                    break
            post(self._setupEnde.emit, code)

        threading.Thread(target=lauf, daemon=True).start()

    def _setup_zeile(self, text):
        nr, anzahl, zeile = text.split("|", 2)
        if zeile.startswith("FORTSCHRITT "):
            try:
                p = int(zeile.split(" ", 2)[1])
            except (ValueError, IndexError):
                return
            self._fortschritt = (int(nr) * 100 + p) // max(1, int(anzahl))
            self.changed.emit()
        elif zeile.startswith("FEHLER "):
            self._hinweis = zeile[7:]
            self.changed.emit()

    def _setup_ende(self, code):
        self._setup = None
        self._fortschritt = -1
        if self._zustand != "einrichten":
            return
        if code == 0 and erkennung_da() and self._sprecher._stimme():
            self._zustand = "aus"
            self.einschalten()
        else:
            meldung = self._hinweis if code not in (126, 127) else _de("Einrichten wurde abgebrochen.")
            self._setze("aus", hinweis=meldung or _de("Gibeon ließ sich nicht einrichten. Bitte später noch einmal versuchen."))

    # ---- Spracherkennung ----------------------------------------------------------------------
    def _modell_laden(self):
        try:
            with self._modell_lock:
                if self._modell is None:
                    _vendor_pfade()
                    from faster_whisper import WhisperModel
                    self._modell = WhisperModel(str(SPRACHE), device="cpu", compute_type="int8",
                                                cpu_threads=max(2, min(8, (os.cpu_count() or 4) // 2)))
            post(self._modellBereit.emit, "")
        except Exception as exc:  # noqa: BLE001
            post(self._modellBereit.emit, str(exc) or exc.__class__.__name__)

    def _modell_fertig(self, fehler):
        if self._zustand != "laedt":
            return
        if fehler:
            self._setze("aus", hinweis=_de("Die Spracherkennung ließ sich nicht starten: {fehler}", fehler=fehler))
            return
        self._mikrofon_an()
        erstes = not config.load()["desktopExtras"].get("gibeonBegruesst")
        self._setze("zuhoeren", hinweis=_de("Sag „Gibeon …“ – zum Beispiel „Gibeon, öffne YouTube“."))
        self._blase.start()
        if erstes:
            extras = {**config.load()["desktopExtras"], "gibeonBegruesst": True}
            config.set_value("desktopExtras", extras)
            self._sag(_de("Hallo, ich bin Gibeon. Sag einfach meinen Namen und dann, was ich tun soll."))

    def _mikrofon_an(self):
        """Im Hintergrund: den ersten Aufnahmeweg suchen, der wirklich Töne liefert."""
        self._hoeren.set()
        self._mic_runde = getattr(self, "_mic_runde", 0) + 1
        threading.Thread(target=self._mitschneiden, args=(self._mic_runde,), daemon=True).start()

    def _mic_fehler(self, runde, text):
        """Mikrofon geht nicht (mehr): Gibeon ganz ausschalten und sagen, warum."""
        if runde != self._mic_runde or self._zustand == "aus":
            return
        self.ausschalten()
        self._setze("aus", hinweis=text)

    def _mitschneiden(self, runde):
        import numpy as np
        proc, erster, fehler = mikrofon_starten()
        if proc is None:
            post(self._mic_fehler, runde,
                 _de("Gibeon bekommt keinen Ton vom Mikrofon ({fehler}). Ist in der Systemsteuerung › Ton ein Mikrofon gewählt?",
                     fehler=fehler))
            return
        if not self._hoeren.is_set() or runde != self._mic_runde:     # inzwischen aus- oder neu eingeschaltet
            proc.terminate()
            return
        self._mic = proc
        seg = Segmentierer()
        zuletzt = 0.0
        roh = erster
        while self._hoeren.is_set() and runde == self._mic_runde:
            if not roh:
                roh = lies_genau(proc.stdout, BLOCK * 2)
                if not roh:
                    break
            block = np.frombuffer(roh, dtype=np.int16)
            rms = float(np.sqrt(np.mean(block.astype(np.float32) ** 2)))
            jetzt = time.monotonic()
            if jetzt - zuletzt > 0.08:
                zuletzt = jetzt
                post(self._pegelSig.emit, min(1.0, rms / 4000.0))
            # Während Gibeon spricht oder nachdenkt, nicht zuhören (sonst hört sie sich selbst)
            if self._sprecher.speaking or self._denkt:
                seg = Segmentierer()
                roh = b""
                continue
            roh = b""
            fertig = seg.fuettern(rms, block)
            if fertig is not None:
                self._warteschlange.put(np.concatenate(fertig).astype(np.float32) / 32768.0)
        if proc.poll() is None:
            proc.terminate()
        if self._hoeren.is_set():
            post(self._mic_fehler, runde, _de("Das Mikrofon wurde getrennt."))

    def _modell_bereithalten(self):
        """Im Erkenner-Faden, unter der Sperre: Spracherkennung laden, falls sie gerade schläft."""
        if self._modell is None and erkennung_da():
            try:
                _vendor_pfade()
                from faster_whisper import WhisperModel
                self._modell = WhisperModel(str(SPRACHE), device="cpu", compute_type="int8",
                                            cpu_threads=max(2, min(8, (os.cpu_count() or 4) // 2)))
            except Exception:  # noqa: BLE001 – beim nächsten Satz noch einmal versuchen
                self._modell = None
        return self._modell

    def _darf_schlafen(self):
        """Lange nichts gesprochen und Gibeon gerade nicht beschäftigt → Spracherkennung freigeben."""
        return (self._modell is not None and not self._denkt and not self._sprecher.speaking
                and time.monotonic() - self._zuletzt_gehoert > RUHE_S
                and time.monotonic() > self._nachfrage_bis)

    def _erkenner(self):
        while True:
            try:
                audio = self._warteschlange.get(timeout=10)
            except queue.Empty:
                if self._darf_schlafen():
                    with self._modell_lock:
                        if self._darf_schlafen():
                            self._modell = None        # rund 1 GB – lädt beim nächsten Satz von selbst wieder
                    speicher.freigeben()
                continue
            if not self._hoeren.is_set():
                continue
            self._zuletzt_gehoert = time.monotonic()
            with self._modell_lock:
                modell = self._modell_bereithalten()
                if modell is None:
                    continue
                try:
                    teile, _info = modell.transcribe(audio, language="de", beam_size=2, without_timestamps=True,
                                                     condition_on_previous_text=False, initial_prompt=HINWEIS,
                                                     vad_filter=False)
                    text = " ".join(t.text.strip() for t in teile).strip()
                except Exception:  # noqa: BLE001
                    text = ""
            if text and not _halluziniert(text):
                post(self._gehoert.emit, text)

    # ---- Verstehen und handeln -------------------------------------------------------------------
    def _kontext(self):
        k = {"heute": dt.date.today()}
        try:
            k["apps"] = self._apps() if self._apps else []
        except Exception:  # noqa: BLE001
            k["apps"] = []
        try:
            k["laufwerke"] = self._laufwerke() if self._laufwerke else []
        except Exception:  # noqa: BLE001
            k["laufwerke"] = []
        return k

    def _verarbeite(self, text):
        if self._zustand not in ("zuhoeren", "spricht"):
            return
        angesprochen, rest = logik.weckwort(text)
        if not angesprochen and time.monotonic() < self._nachfrage_bis:
            angesprochen, rest = True, text.strip()
        if not angesprochen:
            return
        self._blase.stop()
        if not rest:
            self._frage, self._antwort = "", ""
            self._nachfrage_bis = time.monotonic() + NACHFRAGE_S
            self._sag(_de("Ja?"))
            return
        self._frage = rest
        self._antwort = ""
        if self._rueckfrage is not None:
            if self._rueckfrage_beantworten(rest):
                return
        self._ausfuehren(logik.verstehen(rest, self._kontext()), rest)

    def _ausfuehren(self, a, text):
        art = a.get("art")
        heute = dt.date.today()
        if art == "stopp":
            self.stop()
            self._antwort = _de("Okay.")
            self.changed.emit()
        elif art == "aus":
            self._aus_nach_sprechen = True
            self._sag(_de("Bis später."))
        elif art == "url":
            QDesktopServices.openUrl(QUrl(a["url"]))
            self._sag(_de("Ich öffne {name}.", name=a["name"]))
        elif art == "ordner":
            self._starte(["creative-files", a["pfad"]])
            self._sag(_de("Ich öffne {name}.", name=a["name"]))
        elif art == "xdg":
            pfad = _xdg_ordner(a["ordner"])
            if pfad:
                self._starte(["creative-files", pfad])
                self._sag(_de("Ich öffne {name}.", name=a["name"]))
            else:
                self._sag(_de("Den Ordner {name} finde ich nicht.", name=a["name"]))
        elif art == "app":
            if self._starte_app is not None:
                self._starte_app(a["desktop"])
            else:
                self._starte(["gtk-launch", a["desktop"].removesuffix(".desktop")])
            self._sag(_de("Ich starte {name}.", name=a["name"]))
        elif art == "uhrzeit":
            j = dt.datetime.now()
            self._sag(_de("Es ist {zeit}.", zeit=logik.zeit_text(j.hour, j.minute)))
        elif art == "datum":
            self._sag(_de("Heute ist {datum}.", datum=logik.datum_text(heute, heute - dt.timedelta(days=7))))
        elif art == "termin_neu":
            t = termine.neu(a["titel"], a["datum"], a["zeit"])
            self._kalender_auffrischen()
            wann = logik.datum_text(a["datum"], heute)
            if a["zeit"]:
                self._sag(_de("Erledigt: {titel} am {wann} um {zeit}.", titel=t["titel"], wann=wann,
                             zeit=logik.zeit_text(*a["zeit"])).replace("am heute", "heute").replace("am morgen", "morgen"))
            else:
                self._sag(_de("Erledigt: {titel} am {wann}.", titel=t["titel"], wann=wann).replace("am heute", "heute")
                          .replace("am morgen", "morgen"))
        elif art == "termin_loeschen":
            self._termin_loeschen(a)
        elif art == "termine_sagen":
            self._termine_sagen(a.get("datum"))
        elif art == "sagen":
            self._sag(a["text"])
        else:
            self._fragen(a.get("text") or text)

    # ---- Termine ---------------------------------------------------------------------------------
    def _kalender_auffrischen(self):
        if self._kalender is not None:
            try:
                self._kalender.refresh()
            except Exception:  # noqa: BLE001
                pass

    @staticmethod
    def _termin_kurz(t):
        d = dt.date.fromisoformat(t["start"][:10])
        zeit = "" if t.get("ganztag") else " " + _de("um") + " " + logik.zeit_text(int(t["start"][11:13]), int(t["start"][14:16]))
        return f"{t['titel']} {_de('am')} {logik.datum_text(d, dt.date.today())}{zeit}".replace(" am heute", " heute") \
            .replace(" am morgen", " morgen")

    def _termin_loeschen(self, a):
        kand = termine.passend(a.get("datum"), a.get("titel", ""), a.get("zeit"))
        if not kand:
            self._sag(_de("Dazu habe ich keinen Termin gefunden."))
        elif a.get("alle") and a.get("datum"):
            # „Lösche alle Termine am 26.12.“ – ausdrücklich alle an diesem Tag
            termine.loeschen([x["id"] for x in kand])
            self._kalender_auffrischen()
            tag = logik.datum_text(a["datum"], dt.date.today())
            self._sag(_de("Erledigt – {n} Termine {tag} gelöscht.", n=len(kand), tag=tag if tag.startswith((_de("heute"), _de("morgen"))) else _de("am") + " " + tag)
                      if len(kand) > 1 else _de("Gelöscht: {termin}.", termin=self._termin_kurz(kand[0])))
        elif a.get("alle"):
            # Alle kommenden Termine: das lässt sich nicht rückgängig machen – erst nachfragen
            self._rueckfrage = {"art": "alle", "kand": kand}
            self._sag(_de("Soll ich wirklich alle {n} kommenden Termine löschen? Sag ja oder nein.", n=len(kand)))
        elif len(kand) == 1:
            termine.loeschen([kand[0]["id"]])
            self._kalender_auffrischen()
            self._sag(_de("Gelöscht: {termin}.", termin=self._termin_kurz(kand[0])))
        else:
            self._rueckfrage = {"art": "loeschen", "kand": kand}
            namen = ", ".join(self._termin_kurz(t) for t in kand[:4])
            self._sag(_de("Da gibt es {n} Termine: {namen}. Welchen soll ich löschen – oder alle?", n=len(kand), namen=namen))

    def _rueckfrage_beantworten(self, text):
        r, self._rueckfrage = self._rueckfrage, None
        t = logik.norm(text)
        if r["art"] == "alle":
            if t.split()[:1] and t.split()[0] in ("ja", "jawohl", "genau", "klar", "okay", "ok", "mach", "lösch", "lösche"):
                termine.loeschen([x["id"] for x in r["kand"]])
                self._kalender_auffrischen()
                self._sag(_de("Erledigt – {n} Termine gelöscht.", n=len(r["kand"])))
            else:
                self._sag(_de("Gut, ich lösche nichts."))
            return True
        if r["art"] != "loeschen":
            return False
        if t in ("keinen", "nein", "keins", "abbrechen", "doch nicht"):
            self._sag(_de("Gut, ich lösche nichts."))
            return True
        if t in ("alle", "beide", "alle löschen", "beide löschen"):
            termine.loeschen([x["id"] for x in r["kand"]])
            self._kalender_auffrischen()
            self._sag(_de("Erledigt – {n} Termine gelöscht.", n=len(r["kand"])))
            return True
        treffer = [x for x in r["kand"] if any(w in x["titel"].lower() for w in t.split() if len(w) > 2)]
        if len(treffer) == 1:
            termine.loeschen([treffer[0]["id"]])
            self._kalender_auffrischen()
            self._sag(_de("Gelöscht: {termin}.", termin=self._termin_kurz(treffer[0])))
            return True
        return False

    def _termine_sagen(self, datum):
        heute = dt.date.today()
        liste = termine.am(datum) if datum else [t for t in termine.alle() if t["start"][:10] >= heute.isoformat()][:5]
        if not liste:
            wann = logik.datum_text(datum, heute) if datum else _de("in nächster Zeit")
            self._sag(_de("Für {wann} habe ich keine Termine eingetragen.", wann=wann).replace("Für heute", "Heute")
                      .replace("Für morgen", "Morgen"))
            return
        self._sag(" ".join(self._termin_kurz(t) + "." for t in liste))

    # ---- Fragen an Qwen 4 ---------------------------------------------------------------------------
    def _fragen(self, frage):
        if not self._ki.bereit_fuer_fragen():
            self._sag(_de("Für Fragen brauche ich Qwen 4. Öffne einmal Qwen 4 im Startmenü und richte es ein."))
            return
        self._abbruch.clear()
        self._denkt = True
        self._sprecher.beginn()
        self._antwort_roh = ""
        self._setze("denkt")
        verlauf = list(self._verlauf)

        def lauf():
            fehler = ""
            try:
                self._ki.sprachfrage(frage, verlauf, lambda s: post(self._antwortStueck.emit, s), self._abbruch)
            except Exception as exc:  # noqa: BLE001
                fehler = str(exc) or exc.__class__.__name__
            post(self._antwortFertig.emit, fehler)

        threading.Thread(target=lauf, daemon=True).start()

    def _stueck(self, s):
        if self._abbruch.is_set():
            return
        self._antwort_roh += s
        self._antwort = vorlesbar(self._antwort_roh)
        self._sprecher.dazu(s)
        if self._zustand == "denkt" and self._sprecher.speaking:
            self._zustand = "spricht"
        self.changed.emit()

    def _fertig(self, fehler):
        self._denkt = False
        if fehler and not self._antwort_roh:
            self._sag(fehler)
            return
        self._sprecher.ende()
        self._verlauf = (self._verlauf + [{"role": "user", "content": self._frage},
                                          {"role": "assistant", "content": self._antwort_roh.strip()}])[-6:]
        if not self._sprecher.speaking and self._zustand == "denkt":
            self._nach_antwort()

    # ---- Sprechen und Zustand ----------------------------------------------------------------------
    def _sag(self, text):
        self._antwort = text
        self._sprecher.stop()
        teile = saetze(vorlesbar(text))
        if teile and self._sprecher.bereit():
            self._sprecher.sag(teile)
            self._setze("spricht")
        else:
            self._nach_antwort()
        self.changed.emit()

    def _sprecher_geaendert(self):
        if self._sprecher.speaking:
            if self._zustand == "denkt":
                self._setze("spricht")
        elif self._zustand == "spricht" and not self._denkt:
            self._nach_antwort()

    def _nach_antwort(self):
        if self._aus_nach_sprechen:
            self._aus_nach_sprechen = False
            self.ausschalten()
            return
        if self._zustand in ("spricht", "denkt"):
            self._setze("zuhoeren")
        self._nachfrage_bis = time.monotonic() + NACHFRAGE_S
        self._blase.start()

    def _blase_weg(self):
        if self._zustand in ("zuhoeren", "aus"):
            self._frage, self._antwort, self._hinweis = "", "", ""
            self.changed.emit()

    def _setze(self, zustand, frage=None, antwort=None, hinweis=None):
        self._zustand = zustand
        if frage is not None:
            self._frage = frage
        if antwort is not None:
            self._antwort = antwort
        if hinweis is not None:
            self._hinweis = hinweis
        if zustand == "aus":
            self._hoeren.clear()
            if self._hinweis:
                self._blase.start()                 # Fehlermeldung nach einer Weile ausblenden
        self.changed.emit()

    def _setze_pegel(self, v):
        self._pegel = 0.6 * self._pegel + 0.4 * v
        self.changed.emit()

    @staticmethod
    def _starte(argv):
        try:
            subprocess.Popen(argv, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        except OSError:
            pass

    zustand = Property(str, lambda self: self._zustand, notify=changed)
    aktiv = Property(bool, lambda self: self._zustand != "aus", notify=changed)
    frage = Property(str, lambda self: self._frage, notify=changed)
    antwort = Property(str, lambda self: self._antwort, notify=changed)
    hinweis = Property(str, lambda self: self._hinweis, notify=changed)
    pegel = Property(float, lambda self: self._pegel, notify=changed)
    fortschritt = Property(int, lambda self: self._fortschritt, notify=changed)


# Whisper „hört“ in Stille manchmal Abspanntexte – die nie als Befehl nehmen
_GEISTER = ("untertitel", "vielen dank fürs zuschauen", "danke fürs zuschauen", "copyright", "amara.org",
            "untertitelung", "bis zum nächsten mal")


def _halluziniert(text):
    t = text.lower()
    return any(g in t for g in _GEISTER) and not logik.weckwort(text)[0]


def laufwerke():
    """Eingehängte Laufwerke (USB, zweite Platte …) → [(name, pfad)] – Name wie im Dateibrowser:
    eigener Name (Dateien › Umbenennen), sonst der Ordnername unter /run/media, /media, /mnt."""
    eigene = {}
    try:
        import json
        p = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "creative-os" / "dateien-laufwerke.json"
        eigene = {str(k): str(v) for k, v in json.loads(p.read_text(encoding="utf-8")).items() if isinstance(v, str)}
    except (OSError, ValueError, AttributeError):
        pass
    aus = []
    try:
        zeilen = Path("/proc/self/mounts").read_text().splitlines()
    except OSError:
        zeilen = []
    for z in zeilen:
        teile = z.split()
        if len(teile) < 3:
            continue
        ort = teile[1].replace("\\040", " ")
        if not ort.startswith(("/run/media/", "/media/", "/mnt/", "/var/mnt/")):
            continue
        name = eigene.get(ort) or eigene.get(teile[0]) or Path(ort).name
        aus.append((name, ort))
        if Path(ort).name != name:
            aus.append((Path(ort).name, ort))
    return aus


def _xdg_ordner(art):
    if art == "TRASH":
        return "trash:///"
    if art == "HOME":
        return str(Path.home())
    orte = {"DOWNLOAD": QStandardPaths.StandardLocation.DownloadLocation,
            "PICTURES": QStandardPaths.StandardLocation.PicturesLocation,
            "DOCUMENTS": QStandardPaths.StandardLocation.DocumentsLocation,
            "MUSIC": QStandardPaths.StandardLocation.MusicLocation,
            "VIDEOS": QStandardPaths.StandardLocation.MoviesLocation,
            "DESKTOP": QStandardPaths.StandardLocation.DesktopLocation}
    pfad = QStandardPaths.writableLocation(orte[art]) if art in orte else ""
    return pfad if pfad and Path(pfad).is_dir() else ""
