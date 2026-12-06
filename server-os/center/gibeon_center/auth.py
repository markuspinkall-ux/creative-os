"""Anmeldung am Server Center: ein Passwort, Sitzungen per Cookie, Einrichtungscode beim ersten Start."""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text
import hashlib
import hmac
import os
import secrets
import threading
import time

from .util import STATE, Fehler, lese_json, schreibe_datei, schreibe_json

AUTH = os.path.join(STATE, "zugang.json")
CODE = os.path.join(STATE, "einrichtungscode")
SITZUNG_DAUER = 12 * 3600
LANG_DAUER = 30 * 24 * 3600

_lock = threading.Lock()
_sitzungen = {}          # token -> ablauf
_fehlversuche = {}       # ip -> [zeitpunkte]


def _hash(passwort, salz):
    return hashlib.scrypt(passwort.encode(), salt=salz, n=2 ** 14, r=8, p=1, dklen=32).hex()


def eingerichtet():
    return bool(lese_json(AUTH, {}).get("hash"))


def einrichtungscode():
    """Code, den man aus der Ferne zum Einrichten braucht. Steht am Bildschirm des Servers."""
    try:
        with open(CODE, encoding="utf-8") as f:
            code = f.read().strip()
            if code:
                return code
    except FileNotFoundError:
        pass
    code = f"{secrets.randbelow(10 ** 6):06d}"
    schreibe_datei(CODE, code + "\n")
    return code


def setze_passwort(passwort):
    if not isinstance(passwort, str) or len(passwort) < 8:
        raise Fehler(tr("Das Passwort braucht mindestens 8 Zeichen."))
    salz = secrets.token_bytes(16)
    schreibe_json(AUTH, {"salz": salz.hex(), "hash": _hash(passwort, salz)})
    try:
        os.unlink(CODE)
    except FileNotFoundError:
        pass
    with _lock:
        _sitzungen.clear()


def pruefe_passwort(passwort):
    daten = lese_json(AUTH, {})
    if not daten.get("hash") or not isinstance(passwort, str):
        return False
    return hmac.compare_digest(_hash(passwort, bytes.fromhex(daten["salz"])), daten["hash"])


def zu_viele_versuche(ip):
    jetzt = time.time()
    with _lock:
        liste = [t for t in _fehlversuche.get(ip, []) if jetzt - t < 300]
        _fehlversuche[ip] = liste
        return len(liste) >= 8


def fehlversuch(ip):
    with _lock:
        _fehlversuche.setdefault(ip, []).append(time.time())


def neue_sitzung(lang=False):
    token = secrets.token_urlsafe(32)
    dauer = LANG_DAUER if lang else SITZUNG_DAUER
    with _lock:
        _sitzungen[token] = time.time() + dauer
    return token, dauer


def gueltig(token):
    if not token:
        return False
    with _lock:
        ablauf = _sitzungen.get(token)
        if not ablauf:
            return False
        if ablauf < time.time():
            _sitzungen.pop(token, None)
            return False
        return True


def abmelden(token):
    with _lock:
        _sitzungen.pop(token, None)
