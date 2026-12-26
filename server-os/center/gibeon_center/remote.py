"""Gibeon Remote im Server: weckt PCs im Heimnetz, wenn das Handy unterwegs ist.

Das Handy erreicht den Server über seine Webadresse (Caddy reicht /gibeon-remote/* an das Server Center
weiter). Gekoppelt wird per QR-Code aus dem Server Center; jede Anfrage trägt eine Signatur
(HMAC-SHA256 mit dem Schlüssel aus dem QR-Code), das Geheimnis geht nie übers Netz.

* POST /gibeon-remote/wecken  {"mac"}                         – Magic Packet ins Heimnetz
* POST /gibeon-remote/status  {"adressen", "port"}            – läuft der PC (Gibeon Remote antwortet)?
* GET  /gibeon-remote/GibeonRemote.apk                         – die App selbst (frei, ohne Anmeldung)
* POST /gibeon-remote/weiter  {"adresse", "port", "methode", "pfad", "koepfe", "inhalt"}
                              – Befehl an den PC weiterreichen (der PC prüft seine eigene Signatur)
"""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

import base64
import hashlib
import hmac
import ipaddress
import json
import os
import re
import secrets
import socket
import threading
import time
import urllib.error
import urllib.request

from .util import STATE, Fehler

DATEI = os.path.join(STATE, "remote.json")
MAX_ABWEICHUNG = 120
PRAEFIX = "gibeon-remote:"
MAC_RE = re.compile(r"^[0-9a-f]{2}([:-][0-9a-f]{2}){5}$")
PC_PFADE = ("/status", "/aktion", "/hallo")
KOEPFE = ("X-Gibeon-Remote-Geraet", "X-Gibeon-Remote-Zeit", "X-Gibeon-Remote-Signatur")

_lock = threading.Lock()
_gesehen = {}

# Die App liegt im Server-Image; fehlt sie (ältere Installation), holt der Server sie einmal von GitHub
APK_NAME = "GibeonRemote.apk"
APK_PFAD = "/gibeon-remote/" + APK_NAME
APK_IM_IMAGE = "/usr/share/gibeon-center/" + APK_NAME
APK_QUELLE = "https://github.com/markuspinkall-ux/creative-os/releases/download/gibeon-remote/" + APK_NAME
_apk_lock = threading.Lock()


def apk_datei(holen=urllib.request.urlopen):
    """Pfad der APK zum Ausliefern (Image, sonst Kopie im Zustand) – oder None."""
    if os.path.isfile(APK_IM_IMAGE) and os.path.getsize(APK_IM_IMAGE) > 100_000:
        return APK_IM_IMAGE
    ziel = os.path.join(STATE, APK_NAME)
    with _apk_lock:
        frisch = os.path.isfile(ziel) and time.time() - os.path.getmtime(ziel) < 7 * 24 * 3600
        if not frisch:
            try:
                with holen(APK_QUELLE, timeout=60) as r:
                    roh = r.read(64 * 1024 * 1024)
                if roh[:2] == b"PK" and len(roh) > 100_000:      # eine echte APK (ZIP), keine Fehlerseite
                    with open(ziel + ".neu", "wb") as f:
                        f.write(roh)
                    os.replace(ziel + ".neu", ziel)
            except (OSError, urllib.error.URLError):
                pass                                            # dann die alte Kopie, falls vorhanden
        return ziel if os.path.isfile(ziel) else None


def qr_svg(text):
    from .qrcodegen import QrCode
    qr = QrCode.encode_text(text, QrCode.Ecc.MEDIUM)
    n, rand = qr.get_size(), 3
    teile = [f"M{x + rand},{y + rand}h1v1h-1z" for y in range(n) for x in range(n) if qr.get_module(x, y)]
    g = n + 2 * rand
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {g} {g}" shape-rendering="crispEdges">'
            f'<rect width="100%" height="100%" fill="#ffffff"/><path d="{" ".join(teile)}" fill="#1b1f3a"/></svg>')


def _adresse(adresse):
    adresse = (adresse or "").strip().rstrip("/")
    if not re.match(r"^https?://[A-Za-z0-9.-]+(:[0-9]{1,5})?$", adresse):
        raise Fehler(tr("Bitte eine Webadresse wie https://meinserver.duckdns.org angeben."))
    return adresse


def app_download(adresse):
    """QR-Code, mit dem das Handy die App direkt vom eigenen Server lädt."""
    url = _adresse(adresse) + APK_PFAD
    return {"url": url, "svg": qr_svg(url)}


def signatur(geheimnis, zeit, methode, pfad, inhalt=b""):
    nachricht = f"{zeit}\n{methode.upper()}\n{pfad}\n".encode() + inhalt
    return hmac.new(geheimnis.encode(), nachricht, hashlib.sha256).hexdigest()


# ---- Schlüssel ---------------------------------------------------------------------------------------

def _lade():
    try:
        with open(DATEI, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _speichere(d):
    os.makedirs(os.path.dirname(DATEI), exist_ok=True)
    tmp = DATEI + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, indent=1)
    os.chmod(tmp, 0o600)
    os.replace(tmp, DATEI)


def schluessel(neu=False):
    """{"id", "geheimnis"} – mit neu=True ein neuer Schlüssel (alte Kopplungen gelten dann nicht mehr)."""
    with _lock:
        d = _lade()
        if neu or not d.get("geheimnis"):
            d = {"id": "server-" + secrets.token_hex(4), "geheimnis": secrets.token_urlsafe(32),
                 "angelegt": int(time.time())}
            _speichere(d)
        return d


def kopplung(adresse):
    """QR-Code (Text) für die App: Webadresse des Servers und Schlüssel."""
    adresse = _adresse(adresse)
    s = schluessel()
    daten = {"v": 1, "typ": "server", "url": adresse + "/gibeon-remote", "id": s["id"], "geheimnis": s["geheimnis"]}
    roh = json.dumps(daten, separators=(",", ":")).encode()
    text = PRAEFIX + base64.urlsafe_b64encode(roh).decode().rstrip("=")
    return {"text": text, "svg": qr_svg(text), "url": daten["url"]}


def pruefe(koepfe, methode, pfad, inhalt, jetzt=None):
    jetzt = time.time() if jetzt is None else jetzt
    s = _lade()
    if not s.get("geheimnis"):
        return False
    sig = (koepfe.get(KOEPFE[2]) or "").strip().lower()
    try:
        zeit = int(koepfe.get(KOEPFE[1]) or "")
    except ValueError:
        return False
    if (koepfe.get(KOEPFE[0]) or "") != s["id"] or len(sig) != 64 or abs(jetzt - zeit) > MAX_ABWEICHUNG:
        return False
    if not hmac.compare_digest(signatur(s["geheimnis"], zeit, methode, pfad, inhalt), sig):
        return False
    with _lock:
        for k in [k for k, t in _gesehen.items() if jetzt - t > 2 * MAX_ABWEICHUNG]:
            del _gesehen[k]
        if sig in _gesehen:
            return False
        _gesehen[sig] = jetzt
    return True


# ---- Aufwecken und Weiterreichen -----------------------------------------------------------------------

def magic_packet(mac):
    m = bytes.fromhex(mac.replace(":", "").replace("-", ""))
    return b"\xff" * 6 + m * 16


def _rundsende_adressen():
    """255.255.255.255 und die Rundsende-Adressen der eigenen Netze (manche Router brauchen die)."""
    ziele = ["255.255.255.255"]
    try:
        import subprocess
        r = subprocess.run(["ip", "-4", "-o", "addr", "show", "scope", "global"], capture_output=True, text=True, timeout=5)
        for zeile in r.stdout.splitlines():
            m = re.search(r"inet ([0-9.]+/[0-9]+)", zeile)
            if m:
                netz = ipaddress.ip_interface(m.group(1)).network
                if netz.prefixlen < 31:
                    ziele.append(str(netz.broadcast_address))
    except Exception:  # noqa: BLE001
        pass
    return ziele


def wecken(mac, senden=None):
    mac = str(mac or "").strip().lower()
    if not MAC_RE.match(mac):
        raise Fehler(tr("Ungültige Netzwerkadresse (MAC)."))
    paket = magic_packet(mac)
    gesendet = 0
    ziele = _rundsende_adressen()
    for ziel in ziele:
        for port in (9, 7):
            try:
                if senden:
                    senden(paket, ziel, port)
                else:
                    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                    s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
                    s.sendto(paket, (ziel, port))
                    s.close()
                gesendet += 1
            except OSError:
                pass
    if not gesendet:
        raise Fehler(tr("Das Weck-Signal konnte nicht gesendet werden."), 500)
    return {"ok": True, "gesendet": gesendet}


def _heimnetz(adresse):
    try:
        ip = ipaddress.ip_address(str(adresse))
    except ValueError:
        raise Fehler(tr("Ungültige Adresse."))
    if ip.version != 4 or not ip.is_private or ip.is_loopback or ip.is_link_local:
        raise Fehler(tr("Nur Adressen im Heimnetz sind erlaubt."), 403)
    return str(ip)


def _port(port):
    try:
        p = int(port)
    except (TypeError, ValueError):
        raise Fehler(tr("Ungültiger Port."))
    if not 1024 <= p <= 65535:
        raise Fehler(tr("Ungültiger Port."))
    return p


def status(adressen, port):
    port = _port(port)
    for a in list(adressen or [])[:4]:
        a = _heimnetz(a)
        try:
            with urllib.request.urlopen(f"http://{a}:{port}/hallo", timeout=2.5) as r:
                if json.loads(r.read(4096) or b"{}").get("typ") == "gibeon-remote":
                    return {"an": True, "adresse": a}
        except (OSError, ValueError, urllib.error.URLError):
            continue
    return {"an": False}


def weiter(adresse, port, methode, pfad, koepfe, inhalt):
    adresse, port = _heimnetz(adresse), _port(port)
    methode = str(methode or "GET").upper()
    if methode not in ("GET", "POST") or pfad not in PC_PFADE:
        raise Fehler(tr("Nicht erlaubt."), 403)
    roh = base64.b64decode(inhalt or "")
    if len(roh) > 4096:
        raise Fehler(tr("Zu groß."), 413)
    if pfad == "/aktion":
        try:
            was = json.loads(roh or b"{}").get("was")
        except (ValueError, AttributeError):
            was = None
        if was == "entsperren":   # den PC aufsperren geht nur direkt im Heimnetz, nie über den Server
            raise Fehler(tr("Entsperren geht nur im Heimnetz."), 403)
    req = urllib.request.Request(f"http://{adresse}:{port}{pfad}", data=roh if methode == "POST" else None, method=methode)
    for k in KOEPFE:
        if (koepfe or {}).get(k):
            req.add_header(k, str(koepfe[k])[:200])
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=6) as r:
            return {"status": r.status, "inhalt": json.loads(r.read(65536) or b"{}")}
    except urllib.error.HTTPError as e:
        try:
            daten = json.loads(e.read(4096) or b"{}")
        except ValueError:
            daten = {}
        return {"status": e.code, "inhalt": daten}
    except (OSError, ValueError):
        return {"status": 504, "inhalt": {"fehler": tr("Der PC antwortet nicht.")}}


def bearbeite(methode, pfad, koepfe, inhalt):
    """Einstieg für den HTTP-Server. Gibt (Status, Daten) zurück."""
    if methode == "GET" and pfad == "/gibeon-remote/hallo":
        return 200, {"typ": "gibeon-remote-server", "v": 1}
    if methode != "POST" or len(inhalt) > 16384:
        return 405, {"fehler": tr("Nicht erlaubt.")}
    if not pruefe(koepfe, methode, pfad, inhalt):
        time.sleep(0.5)
        return 401, {"fehler": tr("Nicht gekoppelt.")}
    try:
        d = json.loads(inhalt or b"{}")
    except ValueError:
        return 400, {"fehler": tr("Ungültige Anfrage.")}
    if not isinstance(d, dict):
        return 400, {"fehler": tr("Ungültige Anfrage.")}
    try:
        if pfad == "/gibeon-remote/wecken":
            return 200, wecken(d.get("mac"))
        if pfad == "/gibeon-remote/status":
            return 200, status(d.get("adressen"), d.get("port", 47110))
        if pfad == "/gibeon-remote/weiter":
            return 200, weiter(d.get("adresse"), d.get("port", 47110), d.get("methode"), d.get("pfad"),
                               d.get("koepfe"), d.get("inhalt"))
    except Fehler as e:
        return e.status, {"fehler": e.meldung}
    return 404, {"fehler": tr("Unbekannte Adresse.")}
