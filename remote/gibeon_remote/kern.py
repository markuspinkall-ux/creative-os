"""Gibeon Remote – der PC-Teil: Kopplung, Anmeldung der Handys und was der PC auf Zuruf tut.

Das Handy (App „Gibeon Remote“) wird per QR-Code gekoppelt. Der Code enthält Name, Adressen und
Netzwerkadresse (MAC) des PCs und ein Geheimnis nur für dieses Handy. Jede Anfrage des Handys trägt
eine Signatur (HMAC-SHA256) über Zeit, Methode, Pfad und Inhalt – das Geheimnis selbst geht nie
übers Netz. Anfragen älter als zwei Minuten oder doppelt gesendete werden abgelehnt.
"""
import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import threading
import time
from pathlib import Path

PORT = 47110
VERSION = 1
MAX_ABWEICHUNG = 120          # Sekunden zwischen Uhr des Handys und des PCs
PRAEFIX = "gibeon-remote:"    # Anfang jedes QR-Codes

KOPF_GERAET = "X-Gibeon-Remote-Geraet"
KOPF_ZEIT = "X-Gibeon-Remote-Zeit"
KOPF_SIGNATUR = "X-Gibeon-Remote-Signatur"

AKTIONEN = ("herunterfahren", "neustart", "schlafen", "sperren", "leiser", "lauter", "stumm")
# Entsperren (das Handy prüft vorher Gesicht oder Fingerabdruck) – nur, wenn es in der Systemsteuerung
# eingeschaltet ist, und nur direkt im Heimnetz (der Gibeon OS Server reicht es nicht weiter)
ENTSPERREN = "entsperren"


# ---- Signatur (gleich in App, PC und Server) ------------------------------------------------------

def signatur(geheimnis, zeit, methode, pfad, inhalt=b""):
    """Hex-HMAC über „Zeit\\nMETHODE\\nPfad\\nInhalt“."""
    if isinstance(inhalt, str):
        inhalt = inhalt.encode()
    nachricht = f"{zeit}\n{methode.upper()}\n{pfad}\n".encode() + inhalt
    return hmac.new(geheimnis.encode(), nachricht, hashlib.sha256).hexdigest()


class Pruefer:
    """Prüft die Köpfe einer Anfrage gegen die gekoppelten Geräte (mit Schutz vor Wiederholung)."""

    def __init__(self, geheimnis_von):
        self._geheimnis_von = geheimnis_von     # id → Geheimnis oder None
        self._gesehen = {}
        self._lock = threading.Lock()

    def pruefe(self, koepfe, methode, pfad, inhalt=b"", jetzt=None):
        """Gibt die Geräte-ID zurück oder None."""
        jetzt = time.time() if jetzt is None else jetzt
        gid = (koepfe.get(KOPF_GERAET) or "").strip()
        sig = (koepfe.get(KOPF_SIGNATUR) or "").strip().lower()
        try:
            zeit = int(koepfe.get(KOPF_ZEIT) or "")
        except ValueError:
            return None
        if not gid or len(sig) != 64 or abs(jetzt - zeit) > MAX_ABWEICHUNG:
            return None
        geheimnis = self._geheimnis_von(gid)
        if not geheimnis:
            return None
        if not hmac.compare_digest(signatur(geheimnis, zeit, methode, pfad, inhalt), sig):
            return None
        with self._lock:
            for k in [k for k, t in self._gesehen.items() if jetzt - t > 2 * MAX_ABWEICHUNG]:
                del self._gesehen[k]
            if sig in self._gesehen:
                return None
            self._gesehen[sig] = jetzt
        return gid


# ---- Gekoppelte Handys -------------------------------------------------------------------------------

def ordner():
    basis = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return Path(basis) / "gibeon-remote"


def geraete_datei():
    return ordner() / "geraete.json"


def einstellungen_datei():
    return ordner() / "einstellungen.json"


def entsperren_erlaubt():
    try:
        return json.loads(einstellungen_datei().read_text(encoding="utf-8")).get("entsperren") is True
    except (OSError, ValueError, AttributeError):
        return False


def setze_entsperren(an):
    datei = einstellungen_datei()
    try:
        d = json.loads(datei.read_text(encoding="utf-8"))
        if not isinstance(d, dict):
            d = {}
    except (OSError, ValueError):
        d = {}
    d["entsperren"] = bool(an)
    datei.parent.mkdir(parents=True, exist_ok=True)
    tmp = datei.with_suffix(".neu")
    tmp.write_text(json.dumps(d), encoding="utf-8")
    os.chmod(tmp, 0o600)
    tmp.replace(datei)


def aktionen():
    """Was das Handy gerade auslösen darf."""
    return list(AKTIONEN) + ([ENTSPERREN] if entsperren_erlaubt() else [])


def lade_geraete():
    try:
        daten = json.loads(geraete_datei().read_text(encoding="utf-8"))
        return [g for g in daten.get("geraete", []) if isinstance(g, dict) and g.get("id") and g.get("geheimnis")]
    except (OSError, ValueError):
        return []


def speichere_geraete(liste):
    d = ordner()
    d.mkdir(parents=True, exist_ok=True)
    tmp = geraete_datei().with_suffix(".tmp")
    tmp.write_text(json.dumps({"geraete": liste}, ensure_ascii=False, indent=1), encoding="utf-8")
    os.chmod(tmp, 0o600)
    tmp.replace(geraete_datei())


def neues_geraet(name="Handy"):
    """Legt ein Handy an (noch nicht verbunden) und gibt den Eintrag zurück."""
    g = {"id": secrets.token_hex(6), "name": name, "geheimnis": secrets.token_urlsafe(32),
         "angelegt": int(time.time()), "zuletzt": 0}
    liste = lade_geraete()
    # Nie verwendete Einträge (QR-Code nie gescannt) älter als ein Tag fallen weg
    liste = [x for x in liste if x.get("zuletzt") or time.time() - x.get("angelegt", 0) < 86400]
    liste.append(g)
    speichere_geraete(liste)
    return g


def entferne_geraet(gid):
    speichere_geraete([g for g in lade_geraete() if g["id"] != gid])


def geheimnis_von(gid):
    for g in lade_geraete():
        if g["id"] == gid:
            return g["geheimnis"]
    return None


def merke_kontakt(gid, name=None):
    liste = lade_geraete()
    for g in liste:
        if g["id"] == gid:
            g["zuletzt"] = int(time.time())
            if name:
                g["name"] = str(name)[:40]
    speichere_geraete(liste)


# ---- Netzwerk ----------------------------------------------------------------------------------------

def kabel_schnittstellen():
    """Kabelgebundene Netzwerkkarten: [(Name, MAC, verbunden)] – nur über diese klappt das Aufwecken."""
    out = []
    netz = Path("/sys/class/net")
    for d in sorted(netz.iterdir()) if netz.exists() else []:
        try:
            if (d / "wireless").exists() or not (d / "device").exists():
                continue
            if (d / "type").read_text().strip() != "1":
                continue
            mac = (d / "address").read_text().strip().lower()
            an = (d / "carrier").read_text().strip() == "1" if (d / "operstate").read_text().strip() == "up" else False
        except OSError:
            continue
        if mac and mac != "00:00:00:00:00:00":
            out.append((d.name, mac, an))
    out.sort(key=lambda s: not s[2])
    return out


def eigene_adressen():
    """IPv4-Adressen im Heimnetz (ohne 127.x)."""
    adressen = []
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("192.0.2.1", 9))          # sendet nichts, sucht nur den Weg
        adressen.append(s.getsockname()[0])
        s.close()
    except OSError:
        pass
    try:
        for a in subprocess.run(["hostname", "-I"], capture_output=True, text=True, timeout=3).stdout.split():
            if "." in a and not a.startswith("127.") and a not in adressen:
                adressen.append(a)
    except (OSError, subprocess.SubprocessError):
        pass
    return adressen


def wol_zustand(schnittstelle):
    """True/False, ob die Karte auf Magic Packets hört (None = unbekannt)."""
    try:
        r = subprocess.run(["nmcli", "-g", "GENERAL.CONNECTION", "device", "show", schnittstelle],
                           capture_output=True, text=True, timeout=5)
        verbindung = r.stdout.strip()
        if verbindung:
            r = subprocess.run(["nmcli", "-g", "802-3-ethernet.wake-on-lan", "connection", "show", verbindung],
                               capture_output=True, text=True, timeout=5)
            wert = r.stdout.strip()
            if wert:
                return "magic" in wert or wert == "default"   # „default“: unsere Voreinstellung (magic)
    except (OSError, subprocess.SubprocessError):
        pass
    return None


# Rechnernamen aus der Zeit vor „Gibeon OS“ (und Fedora-Standard) – im Handy steht dann „Gibeon OS“
ALTE_NAMEN = {"creative-os", "creativeos", "creative", "localhost", "localhost.localdomain", "fedora", "gibeon-os"}


def rechnername():
    """Anzeigename des PCs für das Handy."""
    name = _rechnername()
    return "Gibeon OS" if name.strip().lower() in ALTE_NAMEN else name


def _rechnername():
    try:
        r = subprocess.run(["hostnamectl", "--pretty"], capture_output=True, text=True, timeout=3)
        if r.stdout.strip():
            return r.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return socket.gethostname() or "Gibeon-PC"


# ---- QR-Code -----------------------------------------------------------------------------------------

def kopplungs_text(g, name=None, adressen=None, mac=None, port=PORT):
    """Inhalt des QR-Codes für ein Handy."""
    if adressen is None:
        adressen = eigene_adressen()
    if mac is None:
        karten = kabel_schnittstellen()
        mac = karten[0][1] if karten else ""
    daten = {"v": VERSION, "typ": "pc", "name": name or rechnername(), "id": g["id"], "geheimnis": g["geheimnis"],
             "adressen": adressen, "port": port, "mac": mac}
    roh = json.dumps(daten, separators=(",", ":"), ensure_ascii=False).encode()
    return PRAEFIX + base64.urlsafe_b64encode(roh).decode().rstrip("=")


def lies_kopplungs_text(text):
    if not text.startswith(PRAEFIX):
        raise ValueError("kein Gibeon-Remote-Code")
    roh = text[len(PRAEFIX):]
    roh += "=" * (-len(roh) % 4)
    return json.loads(base64.urlsafe_b64decode(roh))


def qr_svg(text, farbe="#1b1f3a"):
    from .qrcodegen import QrCode
    qr = QrCode.encode_text(text, QrCode.Ecc.MEDIUM)
    n, rand = qr.get_size(), 3
    teile = [f"M{x + rand},{y + rand}h1v1h-1z" for y in range(n) for x in range(n) if qr.get_module(x, y)]
    g = n + 2 * rand
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {g} {g}" shape-rendering="crispEdges">'
            f'<rect width="100%" height="100%" fill="#ffffff"/><path d="{" ".join(teile)}" fill="{farbe}"/></svg>')


# ---- Zustand und Aktionen ----------------------------------------------------------------------------

def _lies(pfad):
    try:
        return Path(pfad).read_text()
    except OSError:
        return ""


_cpu_vorher = [None]


def cpu_prozent():
    teile = _lies("/proc/stat").split("\n", 1)[0].split()[1:]
    if not teile:
        return None
    werte = [int(x) for x in teile]
    leer, summe = werte[3] + (werte[4] if len(werte) > 4 else 0), sum(werte)
    alt = _cpu_vorher[0]
    _cpu_vorher[0] = (leer, summe)
    if not alt or summe == alt[1]:
        time.sleep(0.2)
        return cpu_prozent() if alt is None else None
    return round(100 * (1 - (leer - alt[0]) / (summe - alt[1])))


def speicher():
    werte = {}
    for zeile in _lies("/proc/meminfo").splitlines():
        k, _, v = zeile.partition(":")
        if v.strip().endswith("kB"):
            werte[k] = int(v.split()[0]) * 1024
    if "MemTotal" not in werte:
        return None, None
    return werte["MemTotal"] - werte.get("MemAvailable", 0), werte["MemTotal"]


def gpu_temperatur():
    if shutil.which("nvidia-smi"):
        try:
            r = subprocess.run(["nvidia-smi", "--query-gpu=temperature.gpu", "--format=csv,noheader,nounits"],
                               capture_output=True, text=True, timeout=4)
            return int(r.stdout.split()[0])
        except (OSError, subprocess.SubprocessError, ValueError, IndexError):
            pass
    for hw in Path("/sys/class/hwmon").glob("hwmon*"):
        if _lies(hw / "name").strip() == "amdgpu":
            t = _lies(hw / "temp1_input").strip()
            if t.isdigit():
                return int(t) // 1000
    return None


def zustand():
    belegt, gesamt = speicher()
    try:
        laufzeit = int(float(_lies("/proc/uptime").split()[0]))
    except (ValueError, IndexError):
        laufzeit = None
    karten = kabel_schnittstellen()
    return {"typ": "gibeon-remote", "v": VERSION, "name": rechnername(), "an": True, "laufzeit": laufzeit,
            "cpu": cpu_prozent(), "ram_belegt": belegt, "ram_gesamt": gesamt, "gpu_temp": gpu_temperatur(),
            "mac": karten[0][1] if karten else "", "aktionen": aktionen()}


BEFEHLE = {
    "herunterfahren": [["systemctl", "poweroff"]],
    "neustart": [["systemctl", "reboot"]],
    "schlafen": [["systemctl", "suspend"]],
    "sperren": [["loginctl", "lock-session"], ["loginctl", "lock-sessions"]],
    "leiser": [["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", "5%-"]],
    "lauter": [["wpctl", "set-volume", "-l", "1.0", "@DEFAULT_AUDIO_SINK@", "5%+"]],
    "stumm": [["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "toggle"]],
}


def eigene_sitzung(lauf=subprocess.run):
    """Die grafische Sitzung des Benutzers (der Dienst selbst läuft außerhalb davon)."""
    try:
        r = lauf(["loginctl", "show-user", str(os.getuid()), "-p", "Display", "--value"],
                 capture_output=True, text=True, timeout=5)
        sid = r.stdout.strip()
        return sid if re.fullmatch(r"[A-Za-z0-9_-]{1,32}", sid) else None
    except (OSError, subprocess.SubprocessError):
        return None


def fuehre_aus(was, starte=subprocess.Popen, sitzung=eigene_sitzung):
    """Startet die Aktion (ohne auf das Ende zu warten – beim Herunterfahren kommt keine Antwort mehr)."""
    if was in ("sperren", ENTSPERREN):
        if was == ENTSPERREN and not entsperren_erlaubt():
            raise PermissionError(was)
        sid = sitzung()
        if sid:
            befehl = ["loginctl", "lock-session" if was == "sperren" else "unlock-session", sid]
            starte(befehl, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            return befehl
        if was == ENTSPERREN:
            raise FileNotFoundError("loginctl")
    if was not in BEFEHLE:
        raise ValueError(was)
    for befehl in BEFEHLE[was]:
        if shutil.which(befehl[0]) or starte is not subprocess.Popen:
            starte(befehl, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            return befehl
    raise FileNotFoundError(BEFEHLE[was][0][0])
