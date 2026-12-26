"""Gibeon Datenrettung – der Kern ohne Oberfläche.

Ablauf: 1) die Speicherkarte EINMAL komplett in eine Datei kopieren (GNU ddrescue, liest erst die guten
Stellen, versucht die schlechten später; die Karte wird nie beschrieben), 2) in dieser Kopie nach Fotos
und Videos suchen (PhotoRec aus TestDisk – findet Dateien auch ohne Dateisystem), 3) die gewünschten
Funde mit Datum als Namen in einen Ordner kopieren.

ddrescue (GPL-3.0) und PhotoRec (GPL-2.0+) laufen als eigene Programme, Gibeon OS liefert sie mit.
"""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

import json
import os
import re
import shutil
import subprocess
import time
from datetime import datetime
from pathlib import Path

HELFER = "/usr/libexec/gibeon-datenrettung-kopie"
FOTO_ENDUNGEN = {".jpg", ".jpeg", ".png", ".heic", ".heif", ".webp", ".gif", ".bmp", ".tif", ".tiff", ".dng", ".cr2", ".nef", ".arw"}
VIDEO_ENDUNGEN = {".mp4", ".mov", ".3gp", ".m4v", ".avi", ".mkv", ".mts"}
# PhotoRec-Dateiarten (Namen aus „photorec /cmd … fileopt“)
# „mov“ deckt auch MP4/3GP-Videos der Handys ab, „tif“ auch DNG; „heic“ kennt PhotoRec erst ab 7.2
PHOTOREC_ARTEN = ("jpg", "png", "gif", "bmp", "tif", "mov", "riff", "mpg", "mkv", "raw", "crw", "orf")

# Pfade, die nie gerettet werden dürfen (dort läuft das System)
SYSTEM_EINHAENGEPUNKTE = {"/", "/sysroot", "/boot", "/boot/efi", "/var", "/usr", "/home", "/var/home", "/etc"}


# ---- Laufwerke ---------------------------------------------------------------------------------------

def _gb(n):
    return f"{n / 1e9:.1f} GB".replace(".", ",") if n < 100e9 else f"{round(n / 1e9)} GB"


def laufwerke(lsblk_json=None):
    """Wechseldatenträger (SD-Karten, USB-Sticks, Kartenleser) – nie die Systemplatte."""
    if lsblk_json is None:
        try:
            r = subprocess.run(["lsblk", "-J", "-b", "-o",
                                "NAME,PATH,SIZE,TYPE,TRAN,RM,HOTPLUG,MODEL,VENDOR,FSTYPE,LABEL,MOUNTPOINTS"],
                               capture_output=True, text=True, timeout=10)
            lsblk_json = r.stdout
        except (OSError, subprocess.SubprocessError):
            return []
    try:
        geraete = json.loads(lsblk_json).get("blockdevices", [])
    except ValueError:
        return []
    out = []
    for g in geraete:
        if g.get("type") != "disk" or not int(g.get("size") or 0):
            continue
        teile = [g] + list(g.get("children") or [])
        punkte = {m for t in teile for m in (t.get("mountpoints") or []) if m}
        if punkte & SYSTEM_EINHAENGEPUNKTE or any(m.startswith(("/boot", "/sysroot")) for m in punkte):
            continue
        tran = (g.get("tran") or "").lower()
        wechsel = bool(g.get("rm")) or bool(g.get("hotplug")) or tran in ("usb", "mmc") or g.get("name", "").startswith("mmcblk")
        if not wechsel:
            continue
        name = " ".join(x for x in ((g.get("vendor") or "").strip(), (g.get("model") or "").strip()) if x)
        art = tr("SD-Karte") if g.get("name", "").startswith("mmcblk") or "card" in name.lower() or "sd" in name.lower().split() else tr("USB-Datenträger")
        formate = [t.get("fstype") for t in teile if t.get("fstype")]
        out.append({
            "pfad": g["path"], "groesse": int(g["size"]), "name": f"{art} · {name or g['name']} {_gb(int(g['size']))}".strip(),
            "info": " · ".join(x for x in (tran.upper() if tran else "", (formate[0].upper() if formate else tr("kein Dateisystem erkannt")),
                                           (teile[-1].get("label") or "")) if x),
            "lesbar": bool(formate),
        })
    return out


# ---- Sichere Kopie (ddrescue) -------------------------------------------------------------------------

def kopie_befehl(geraet, abbild, mapdatei):
    """pkexec-Aufruf des Helfers (der Helfer prüft alles noch einmal als root)."""
    return ["pkexec", HELFER, geraet, str(abbild), str(mapdatei)]


def lies_mapfile(text, groesse=None):
    """Zählt aus der ddrescue-Mapdatei: gelesen, unlesbar, offen (Bytes) und gibt die Bereiche zurück."""
    bereiche = []
    for zeile in text.splitlines():
        zeile = zeile.strip()
        if not zeile or zeile.startswith("#"):
            continue
        teile = zeile.split()
        if len(teile) == 3 and teile[0].startswith("0x") and teile[1].startswith("0x"):
            bereiche.append((int(teile[0], 16), int(teile[1], 16), teile[2]))
    ergebnis = {"gelesen": 0, "unlesbar": 0, "offen": 0, "bereiche": bereiche}
    for _, laenge, st in bereiche:
        if st == "+":
            ergebnis["gelesen"] += laenge
        elif st == "-":
            ergebnis["unlesbar"] += laenge
        else:
            ergebnis["offen"] += laenge
    gesamt = groesse or sum(b[1] for b in bereiche)
    if groesse and sum(b[1] for b in bereiche) < groesse:
        ergebnis["offen"] += groesse - sum(b[1] for b in bereiche)
    ergebnis["gesamt"] = gesamt
    ergebnis["anteil"] = (ergebnis["gelesen"] + ergebnis["unlesbar"]) / gesamt if gesamt else 0.0
    ergebnis["stellen"] = sum(1 for b in bereiche if b[2] == "-")
    return ergebnis


def landkarte(karte, felder=384):
    """Landkarte der Speicherkarte: pro Feld „g“ (gelesen), „u“ (unlesbar), „l“ (wird gelesen) oder „o“ (offen)."""
    gesamt = karte.get("gesamt") or 0
    if not gesamt:
        return ["o"] * felder
    out = []
    for i in range(felder):
        a, e = gesamt * i // felder, gesamt * (i + 1) // felder
        zustand = {"+": 0, "-": 0, "?": 0}
        for pos, laenge, st in karte["bereiche"]:
            ueber = min(e, pos + laenge) - max(a, pos)
            if ueber > 0:
                zustand["+" if st == "+" else "-" if st == "-" else "?"] += ueber
        if zustand["-"] > 0:
            out.append("u")
        elif zustand["?"] > (e - a) * 0.5 or zustand["+"] == 0:
            out.append("o")
        else:
            out.append("g")
    # das erste offene Feld nach gelesenen wird „gerade gelesen“
    for i in range(1, felder):
        if out[i] == "o" and out[i - 1] in "gu":
            out[i] = "l"
            break
    return out


# ---- Suche (PhotoRec) ---------------------------------------------------------------------------------

def suche_befehl(abbild, zielordner, heic=True):
    arten = ",".join(f"{a},enable" for a in PHOTOREC_ARTEN + (("heic",) if heic else ()))
    befehle = f"partition_none,options,keep_corrupted_file_no,fileopt,everything,disable,{arten},wholespace,search"
    return ["photorec", "/log", "/d", str(Path(zielordner) / "fund"), "/cmd", str(abbild), befehle]


def photorec_syntaxfehler(ordner):
    """True, wenn PhotoRec den Befehl nicht verstanden hat (ältere Fassung ohne HEIC)."""
    try:
        return "Syntax error" in (Path(ordner) / "photorec.log").read_text(errors="replace")
    except OSError:
        return False


def lese_position(pid, datei):
    """Wie weit ein Programm in einer Datei gelesen hat (aus /proc/<pid>/fdinfo) – für den Fortschritt."""
    try:
        ziel = os.path.realpath(datei)
        for fd in os.listdir(f"/proc/{pid}/fd"):
            try:
                if os.path.realpath(f"/proc/{pid}/fd/{fd}") == ziel:
                    for zeile in open(f"/proc/{pid}/fdinfo/{fd}"):
                        if zeile.startswith("pos:"):
                            return int(zeile.split()[1])
            except OSError:
                continue
    except OSError:
        pass
    return None


def art_von(pfad):
    e = Path(pfad).suffix.lower()
    if e in FOTO_ENDUNGEN:
        return "foto"
    if e in VIDEO_ENDUNGEN:
        return "video"
    return None


def funde(ordner, bekannt=()):
    """Neue Fotos/Videos in den PhotoRec-Ordnern (fund.1, fund.2, …)."""
    neu = []
    bekannt = set(bekannt)
    for d in sorted(Path(ordner).glob("fund.*")):
        if not d.is_dir():
            continue
        for f in sorted(d.iterdir()):
            if str(f) in bekannt or not f.is_file() or art_von(f) is None:
                continue
            try:
                if time.time() - f.stat().st_mtime < 1.5:     # PhotoRec schreibt die Datei vielleicht noch
                    continue
            except OSError:
                continue
            neu.append(str(f))
    return neu


def untersuche(pfad):
    """Aufnahmedatum (EXIF, sonst None) und ob das Bild unvollständig ist."""
    datum, teilweise = None, False
    if art_von(pfad) != "foto":
        return datum, teilweise
    try:
        from PIL import Image
        with Image.open(pfad) as im:
            try:
                exif = im.getexif()
                roh = exif.get(36867) or exif.get_ifd(0x8769).get(36867) or exif.get(306)
                if roh:
                    datum = datetime.strptime(str(roh).strip()[:19], "%Y:%m:%d %H:%M:%S")
            except (ValueError, KeyError, AttributeError, TypeError):
                pass
            try:
                im.load()
            except OSError:
                teilweise = True
    except Exception:  # noqa: BLE001 – kaputte Funde dürfen das Programm nie stoppen
        teilweise = True
    return datum, teilweise


def zielname(datum, endung, vergeben):
    """„2026-07-12 14.03.00.jpg“, bei gleicher Zeit „… (2).jpg“."""
    basis = datum.strftime("%Y-%m-%d %H.%M.%S") if datum else "Ohne Datum"
    n, name = 1, f"{basis}{endung}"
    while name.lower() in vergeben:
        n += 1
        name = f"{basis} ({n}){endung}"
    vergeben.add(name.lower())
    return name


def retten(dateien, ziel, fortschritt=None):
    """Kopiert [(pfad, datum)] nach ziel. Gibt die Zahl der kopierten Dateien zurück."""
    ziel = Path(ziel)
    ziel.mkdir(parents=True, exist_ok=True)
    vergeben = {p.name.lower() for p in ziel.iterdir()}
    n = 0
    for i, (pfad, datum) in enumerate(dateien):
        endung = Path(pfad).suffix.lower().replace(".jpeg", ".jpg")
        try:
            shutil.copy2(pfad, ziel / zielname(datum, endung, vergeben))
            n += 1
        except OSError:
            pass
        if fortschritt:
            fortschritt(i + 1, len(dateien))
    return n


def freier_platz(ordner):
    p = Path(ordner)
    while not p.exists() and p != p.parent:
        p = p.parent
    try:
        return shutil.disk_usage(p).free
    except OSError:
        return 0


def arbeitsordner(basis=None):
    basis = Path(basis or Path.home() / "Datenrettung")
    d = basis / datetime.now().strftime("%Y-%m-%d %H.%M")
    return d


def bilder_ordner():
    try:
        r = subprocess.run(["xdg-user-dir", "PICTURES"], capture_output=True, text=True, timeout=3)
        if r.stdout.strip() and r.stdout.strip() != str(Path.home()):
            return Path(r.stdout.strip())
    except (OSError, subprocess.SubprocessError):
        pass
    return Path.home() / "Bilder"


def dauer(sek):
    if sek is None or sek < 0:
        return ""
    m = int(sek // 60)
    if m < 1:
        return tr("weniger als 1 Min.")
    if m < 60:
        return tr("ca. {m} Min.", m=m)
    return tr("ca. {h} Std. {m} Min.", h=m // 60, m=m % 60)


_ZAHL = re.compile(r"(\d+)")
