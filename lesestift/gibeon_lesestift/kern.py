"""Lesestift – Kern ohne Qt: Katalog lesen, Stift erkennen, GME-Kopf auswerten.

Der Katalog ist die öffentliche Liste der Audiodateien für tiptoi®-Stifte, die der Hersteller für
den manuellen Download bereitstellt (eine CSV-Zeile pro Produkt: Produkt-ID, Version, Adresse, Name).
Auf dem Stift liegt jedes Buch/Spiel als eine .gme-Datei im obersten Ordner. Im Kopf jeder GME-Datei
stehen ab 0x14 die Produkt-ID (32 bit, little endian) und ab 0x20 ein Text mit Länge, danach ein
Datum JJJJMMTT – das ist die Version.
"""
import os
import re
import struct
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

KATALOG_URL = "https://cdn.ravensburger.de/db/tiptoi.csv"
DATUM = re.compile(rb"((?:19|20)\d{2})(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])")

# Bereiche für die Kacheln (nach Wörtern im Namen) – Reihenfolge = Vorrang
BEREICHE = (
    ("spiel", "Spiele", ("spiel", "quiz", "rätsel", "raetsel", "memo", "domino", "würfel", "wuerfel")),
    ("puzzle", "Puzzles", ("puzzle",)),
    ("globus", "Globus und Karten", ("globus", "welt", "karte", "atlas", "länder", "laender")),
    ("lernen", "Lernen", ("schule", "lern", "rechnen", "lesen", "schreiben", "englisch", "uhr", "zahlen",
                          "buchstaben", "vorschule", "deutsch", "mathe")),
    ("buch", "Bücher", ()),
)
FARBEN = ("#ff8a5c", "#ffb84d", "#7ccf6b", "#4fc3c8", "#5b8def", "#9b7bea", "#ef6fa8", "#f2c94c")


@dataclass
class Produkt:
    pid: int
    version: int
    url: str
    name: str
    titel: str = ""
    datei: str = ""
    bereich: str = "buch"
    farbe: str = FARBEN[0]
    suchtext: str = field(default="", repr=False)


def titel_aus_name(name):
    """Dateiname → lesbarer Titel ("WWW_Unsere_Jahreszeiten" → "WWW Unsere Jahreszeiten")."""
    t = re.sub(r"\.gme$", "", name.strip(), flags=re.I)
    t = re.sub(r"[_]+", " ", t)
    t = re.sub(r"(?<=[a-zäöüß])(?=[A-ZÄÖÜ])", " ", t)     # CamelCase trennen
    return re.sub(r"\s+", " ", t).strip()


def _such(text):
    t = unicodedata.normalize("NFKD", text.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def bereich_von(titel):
    s = _such(titel)
    for key, _, worte in BEREICHE:
        if any(_such(w) in s for w in worte):
            return key
    return "buch"


def katalog_lesen(daten):
    """CSV-Bytes → {Produkt-ID: Produkt}. Bei mehreren Zeilen pro ID gilt die höchste Version.
    Unbrauchbare Zeilen (Kopfzeile, ohne .gme-Adresse) werden übersprungen."""
    if isinstance(daten, bytes):
        try:
            text = daten.decode("utf-8")
        except UnicodeDecodeError:
            text = daten.decode("iso-8859-1")
    else:
        text = daten
    out = {}
    for zeile in text.splitlines():
        teile = [t.strip().strip('"') for t in zeile.split(",")]
        if len(teile) < 4 or ".gme" not in teile[2].lower():
            continue
        try:
            pid, version = int(teile[0]), int(teile[1] or 0)
        except ValueError:
            continue
        url = teile[2]
        if not url.lower().startswith(("http://", "https://")) and not (os.environ.get("GIBEON_LESESTIFT_KATALOG") and url.startswith("file://")):
            continue
        name = ",".join(teile[3:]).strip() or os.path.basename(url)
        datei = os.path.basename(url.split("?")[0]) or (name + ".gme")
        if not datei.lower().endswith(".gme"):
            datei = name + ".gme"
        titel = titel_aus_name(name)
        p = Produkt(pid, version, url, name, titel, datei, bereich_von(titel),
                    FARBEN[pid % len(FARBEN)], _such(titel + " " + str(pid)))
        if pid not in out or out[pid].version < version:
            out[pid] = p
    return out


def suchen(katalog, text, bereich="", grenze=200):
    """Produkte, deren Titel alle Suchwörter enthalten, alphabetisch."""
    worte = _such(text).split()
    treffer = [p for p in katalog.values()
               if (not bereich or p.bereich == bereich) and all(w in p.suchtext for w in worte)]
    treffer.sort(key=lambda p: p.titel.lower())
    return treffer[:grenze]


def gme_kopf(pfad_oder_bytes):
    """(Produkt-ID, Datum als Zahl oder 0) aus dem Kopf einer GME-Datei; None, wenn keine GME."""
    if isinstance(pfad_oder_bytes, (bytes, bytearray)):
        kopf = bytes(pfad_oder_bytes[:0x200])
    else:
        try:
            with open(pfad_oder_bytes, "rb") as f:
                kopf = f.read(0x200)
        except OSError:
            return None
    if len(kopf) < 0x22:
        return None
    pid = struct.unpack_from("<I", kopf, 0x14)[0]
    n = kopf[0x20]
    text = kopf[0x21:0x21 + n]
    if not text or not all(32 <= b < 127 for b in text):
        return None
    rest = kopf[0x21 + n:0x21 + n + 8]
    m = DATUM.fullmatch(rest) if len(rest) == 8 else None
    return pid, int(m.group(0)) if m else 0


@dataclass
class StiftDatei:
    pfad: str
    pid: int
    version: int
    groesse: int


def stift_inhalt(wurzel):
    """Alle GME-Dateien im obersten Ordner des Stifts."""
    out = []
    try:
        eintraege = sorted(os.scandir(wurzel), key=lambda e: e.name.lower())
    except OSError:
        return out
    for e in eintraege:
        if e.is_file() and e.name.lower().endswith(".gme"):
            k = gme_kopf(e.path)
            if k:
                out.append(StiftDatei(e.path, k[0], k[1], e.stat().st_size))
    return out


def ist_stift(wurzel, label=""):
    """Ein eingehängtes Laufwerk ist ein Stift, wenn es so heißt oder oben GME-Dateien liegen."""
    if "tiptoi" in (label or "").lower() or "tiptoi" in os.path.basename(str(wurzel).rstrip("/")).lower():
        return True
    try:
        return any(n.lower().endswith(".gme") for n in os.listdir(wurzel))
    except OSError:
        return False


def stifte_finden(einhaengepunkte=None):
    """Kandidaten unter /run/media/<user> bzw. /media (für Tests: Liste von (Pfad, Label))."""
    if einhaengepunkte is None:
        einhaengepunkte = []
        for basis in (Path("/run/media") / os.environ.get("USER", ""), Path("/media") / os.environ.get("USER", ""),
                      Path("/media")):
            try:
                for d in basis.iterdir():
                    if d.is_dir():
                        einhaengepunkte.append((str(d), d.name))
            except OSError:
                pass
    gesehen, out = set(), []
    for pfad, label in einhaengepunkte:
        if pfad not in gesehen and ist_stift(pfad, label):
            gesehen.add(pfad)
            out.append(pfad)
    return out


def zustand(produkt, stift):
    """'fehlt', 'aktuell' oder 'neuer' (auf dem Stift liegt eine ältere Version)."""
    for d in stift:
        if d.pid == produkt.pid:
            return "neuer" if d.version and produkt.version and d.version < produkt.version else "aktuell"
    return "fehlt"


def sicherer_dateiname(name):
    name = os.path.basename(name)
    name = re.sub(r"[^\w.\- ]", "_", name)
    return name if name.lower().endswith(".gme") else name + ".gme"
