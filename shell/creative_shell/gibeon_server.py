"""Verbindung zu Gibeon OS Server im Heimnetz: finden, anmelden, Freigaben einhängen.

Genutzt von der Systemsteuerung (Seite „Gibeon Server“) und vom Dateibrowser (Freigaben links unter
den Laufwerken). Das Passwort liegt im Schlüsselbund (secret-tool), nicht in einer Datei.
Eingehängt wird über gvfs (gio mount smb://…) – ohne Administratorrechte; die Dateien liegen dann
unter /run/user/<uid>/gvfs/ und lassen sich wie ein normaler Ordner öffnen.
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
import socket
import subprocess
from pathlib import Path

STANDARD_HOST = "gibeon-server.local"
CENTER_PORT = 8770
SERVICE = "_gibeon-center._tcp"
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,39}$")
BENUTZER_RE = re.compile(r"^[a-z][a-z0-9-]{0,31}$")
HOST_RE = re.compile(r"^[A-Za-z0-9.-]{1,253}$")


class ServerFehler(Exception):
    pass


def _config_path():
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "gibeon-server" / "verbindung.json"


def verbindung():
    """{"host", "benutzer", "freigaben": [...]} oder {} wenn nicht verbunden."""
    try:
        data = json.loads(_config_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict) or not HOST_RE.match(str(data.get("host", ""))) \
            or not BENUTZER_RE.match(str(data.get("benutzer", ""))):
        return {}
    data["freigaben"] = [f for f in data.get("freigaben", []) if isinstance(f, str) and NAME_RE.match(f)]
    return data


def _speichere(data):
    p = _config_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".neu")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(p)


# ---- Ansicht im Dateibrowser (nur für dieses Konto) ------------------------------------------------
# Die Systemfreigabe „gibeonosserver“ bringt im Dateibrowser nichts – nur z. B. „www“ ist nützlich.
SYSTEMFREIGABEN = ("gibeonosserver",)


def _ansicht_path():
    return _config_path().with_name("ansicht.json")


def ansicht():
    """{"anzeigen": bool, "namen": {freigabe: eigener Name}} – eigene Namen gelten nur für dich und nur für
    die Verknüpfung im Dateibrowser; auf dem Server heißt die Freigabe weiter wie bisher."""
    try:
        data = json.loads(_ansicht_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    if not isinstance(data, dict):
        data = {}
    namen = data.get("namen") if isinstance(data.get("namen"), dict) else {}
    return {"anzeigen": data.get("anzeigen", True) is not False,
            "namen": {str(k): str(v)[:60] for k, v in namen.items() if isinstance(v, str) and v.strip()}}


def _ansicht_speichern(data):
    p = _ansicht_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".neu")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(p)


def setze_anzeigen(an):
    data = ansicht()
    data["anzeigen"] = bool(an)
    _ansicht_speichern(data)


def umbenennen(freigabe, name):
    """Eigenen Anzeigenamen setzen (leer = wieder der Name der Freigabe)."""
    data = ansicht()
    name = " ".join((name or "").split())[:60]
    if name and name != freigabe:
        data["namen"][freigabe] = name
    else:
        data["namen"].pop(freigabe, None)
    _ansicht_speichern(data)


def ist_systemfreigabe(freigabe):
    return re.sub(r"[^a-z]", "", freigabe.lower()) in SYSTEMFREIGABEN


def sichtbare_freigaben(v=None):
    """[(Freigabe, Anzeigename)] für den Dateibrowser – leer, wenn die Anzeige ausgeschaltet ist."""
    v = verbindung() if v is None else v
    a = ansicht()
    if not v or not a["anzeigen"]:
        return []
    return [(f, a["namen"].get(f, f)) for f in v.get("freigaben", []) if not ist_systemfreigabe(f)]


# ---- Schlüsselbund ----------------------------------------------------------------------------

def _keyring_attrs(host, benutzer):
    return ["application", "gibeon-server", "host", host, "user", benutzer]


def passwort(host, benutzer):
    if not shutil.which("secret-tool"):
        return ""
    try:
        r = subprocess.run(["secret-tool", "lookup", *_keyring_attrs(host, benutzer)],
                           capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return ""
    return r.stdout.rstrip("\n") if r.returncode == 0 else ""


def _passwort_speichern(host, benutzer, pw):
    if not shutil.which("secret-tool"):
        raise ServerFehler(tr("Der Schlüsselbund fehlt (secret-tool) – das Passwort kann nicht sicher gespeichert werden."))
    r = subprocess.run(["secret-tool", "store", "--label", f"Gibeon Server ({benutzer}@{host})",
                        *_keyring_attrs(host, benutzer)], input=pw, capture_output=True, text=True, timeout=20)
    if r.returncode != 0:
        raise ServerFehler(tr("Das Passwort ließ sich nicht im Schlüsselbund speichern."))


def _passwort_vergessen(host, benutzer):
    if shutil.which("secret-tool"):
        subprocess.run(["secret-tool", "clear", *_keyring_attrs(host, benutzer)], capture_output=True, timeout=10)


# ---- Im Heimnetz finden -------------------------------------------------------------------------

def parse_avahi(text):
    """Ausgabe von `avahi-browse -rpt _gibeon-center._tcp` → [{"name", "host", "adresse"}]."""
    gefunden, gesehen = [], set()
    for zeile in text.splitlines():
        teile = zeile.split(";")
        if len(teile) < 9 or teile[0] != "=":
            continue
        name, host, adresse = teile[3].replace("\\032", " "), teile[6], teile[7]
        if host in gesehen or not HOST_RE.match(host):
            continue
        gesehen.add(host)
        gefunden.append({"name": name, "host": host, "adresse": adresse})
    return gefunden


def finden(timeout=6):
    """Gibeon-Server im Heimnetz suchen (Avahi), sonst den Standardnamen probieren."""
    gefunden = []
    if shutil.which("avahi-browse"):
        try:
            r = subprocess.run(["avahi-browse", "-rpt", SERVICE], capture_output=True, text=True, timeout=timeout)
            gefunden = parse_avahi(r.stdout)
        except (OSError, subprocess.SubprocessError):
            pass
    if not gefunden:
        try:
            adresse = socket.getaddrinfo(STANDARD_HOST, CENTER_PORT, proto=socket.IPPROTO_TCP)[0][4][0]
            gefunden = [{"name": "Gibeon OS Server", "host": STANDARD_HOST, "adresse": adresse}]
        except OSError:
            pass
    return gefunden


# ---- Freigaben ----------------------------------------------------------------------------------

def parse_smbclient(text):
    """`smbclient -g -L` → Namen der Freigaben (Ordner), ohne IPC$ & Co."""
    out = []
    for zeile in text.splitlines():
        teile = zeile.split("|")
        if len(teile) >= 2 and teile[0] == "Disk" and NAME_RE.match(teile[1]):
            out.append(teile[1])
    return sorted(set(out))


def freigaben_abrufen(host, benutzer, pw):
    """Welche Freigaben darf dieser Benutzer öffnen? Prüft dabei Name und Passwort."""
    if not shutil.which("smbclient"):
        raise ServerFehler(tr("smbclient fehlt – bitte das nächste Update von Gibeon OS abwarten."))
    env = dict(os.environ, PASSWD=pw)
    try:
        r = subprocess.run(["smbclient", "-g", "-L", f"//{host}", "-U", benutzer, "-m", "SMB3"],
                           capture_output=True, text=True, timeout=20, env=env, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        raise ServerFehler(tr("Der Server antwortet nicht. Ist er eingeschaltet und im selben Netz?")) from None
    text = (r.stdout or "") + (r.stderr or "")
    if "NT_STATUS_LOGON_FAILURE" in text or "NT_STATUS_ACCESS_DENIED" in text:
        raise ServerFehler(tr("Benutzername oder Passwort stimmen nicht."))
    if r.returncode != 0 and "Disk|" not in text:
        if "NT_STATUS_CONNECTION_REFUSED" in text or "NT_STATUS_HOST_UNREACHABLE" in text or "NT_STATUS_IO_TIMEOUT" in text:
            raise ServerFehler(tr("Der Server lässt keine Verbindung zu den Freigaben zu. Gibt es im Server Center unter Freigaben schon eine Freigabe? Dann den Server einmal auf den neuesten Stand bringen – ältere Installationen haben den Freigabe-Port in der Firewall noch zu."))
        raise ServerFehler(tr("Verbindung fehlgeschlagen: {grund}", grund=text.strip().splitlines()[-1][:160] if text.strip() else "?"))
    return parse_smbclient(r.stdout)


def verbinden(host, benutzer, pw):
    host, benutzer = (host or "").strip(), (benutzer or "").strip()
    if not HOST_RE.match(host):
        raise ServerFehler(tr("Bitte eine gültige Serveradresse eingeben."))
    if not BENUTZER_RE.match(benutzer):
        raise ServerFehler(tr("Bitte einen gültigen Benutzernamen eingeben (wie im Server Center angelegt)."))
    if not pw:
        raise ServerFehler(tr("Bitte das Passwort eingeben."))
    namen = freigaben_abrufen(host, benutzer, pw)
    _passwort_speichern(host, benutzer, pw)
    alt = verbindung()
    if alt and (alt["host"], alt["benutzer"]) != (host, benutzer):
        trennen()
    _speichere({"host": host, "benutzer": benutzer, "freigaben": namen})
    return namen


def aktualisieren():
    v = verbindung()
    if not v:
        return []
    namen = freigaben_abrufen(v["host"], v["benutzer"], passwort(v["host"], v["benutzer"]))
    v["freigaben"] = namen
    _speichere(v)
    return namen


def trennen():
    v = verbindung()
    if not v:
        return
    for name in v["freigaben"]:
        aushaengen(name)
    _passwort_vergessen(v["host"], v["benutzer"])
    try:
        _config_path().unlink()
    except OSError:
        pass


# ---- Einhängen (gvfs) ---------------------------------------------------------------------------

def _gvfs_dir():
    return Path(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}") / "gvfs"


def pfad(name, host=None):
    """Eingehängter Ordner einer Freigabe oder None."""
    host = host or verbindung().get("host", "")
    if not host:
        return None
    try:
        for p in _gvfs_dir().iterdir():
            felder = dict(t.split("=", 1) for t in p.name.split(":", 1)[-1].split(",") if "=" in t)
            if p.name.startswith("smb-share:") and felder.get("share", "").lower() == name.lower() \
                    and felder.get("server", "").lower() == host.lower():
                return str(p)
    except OSError:
        pass
    return None


def einhaengen(name):
    """Freigabe einhängen und den Ordner zurückgeben."""
    v = verbindung()
    if not v or name not in v["freigaben"]:
        raise ServerFehler(tr("Diese Freigabe ist nicht (mehr) eingerichtet."))
    vorhanden = pfad(name, v["host"])
    if vorhanden:
        return vorhanden
    if not shutil.which("gio"):
        raise ServerFehler(tr("gio fehlt – Freigaben lassen sich nicht einhängen."))
    pw = passwort(v["host"], v["benutzer"])
    if not pw:
        raise ServerFehler(tr("Das Passwort fehlt im Schlüsselbund – bitte in der Systemsteuerung neu verbinden."))
    # gio fragt nacheinander Benutzer, Domäne und Passwort ab
    eingabe = f"{v['benutzer']}\nWORKGROUP\n{pw}\n"
    try:
        r = subprocess.run(["gio", "mount", f"smb://{v['host']}/{name}"], input=eingabe,
                           capture_output=True, text=True, timeout=30)
    except subprocess.TimeoutExpired:
        raise ServerFehler(tr("Der Server antwortet nicht.")) from None
    ziel = pfad(name, v["host"])
    if ziel:
        return ziel
    grund = (r.stderr or r.stdout or "").strip().splitlines()
    raise ServerFehler(tr("„{name}“ ließ sich nicht öffnen: {grund}", name=name, grund=grund[-1][:160] if grund else "?"))


def aushaengen(name):
    p = pfad(name)
    if p and shutil.which("gio"):
        v = verbindung()
        subprocess.run(["gio", "mount", "-u", f"smb://{v.get('host', '')}/{name}"], capture_output=True, timeout=20)
    return pfad(name) is None


# ---- Rechte (chmod) für Dateien in Freigaben ----------------------------------------------------
# Über SMB lassen sich Linux-Rechte nicht setzen. Das Server Center erledigt es: angemeldet mit
# Benutzer und Passwort der Freigabe – aber ohne das Passwort zu schicken (HMAC mit Einmal-Nummer).
import hashlib  # noqa: E402
import hmac  # noqa: E402
import urllib.error  # noqa: E402
import urllib.request  # noqa: E402


def ort_in_freigabe(datei):
    """Liegt die Datei in einer eingehängten Freigabe des Gibeon Servers? → (freigabe, relativer Pfad)."""
    v = verbindung()
    if not v:
        return None
    datei = os.path.normpath(str(datei))
    for name in v["freigaben"]:
        basis = pfad(name, v["host"])
        if not basis:
            continue
        basis = os.path.normpath(basis)
        if datei == basis:
            return name, ""
        if datei.startswith(basis + os.sep):
            return name, os.path.relpath(datei, basis).replace(os.sep, "/")
    return None


def _center(host, weg, daten=None, timeout=8):
    url = f"http://{host}:{CENTER_PORT}{weg}"
    roh = None if daten is None else json.dumps(daten).encode("utf-8")
    anfrage = urllib.request.Request(url, data=roh, method="POST" if roh is not None else "GET",
                                     headers={"Content-Type": "application/json", "X-Gibeon": "1"})
    try:
        with urllib.request.urlopen(anfrage, timeout=timeout) as r:  # noqa: S310 – nur Heimnetz-Server
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            meldung = json.loads(e.read() or b"{}").get("fehler")
        except ValueError:
            meldung = None
        if e.code == 404 and not meldung:
            meldung = tr("Der Server kennt das noch nicht – bitte Gibeon OS Server aktualisieren.")
        raise ServerFehler(meldung or tr("Der Server lehnt das ab ({code}).", code=e.code)) from None
    except (OSError, ValueError):
        raise ServerFehler(tr("Der Server antwortet nicht.")) from None


def signatur(passwort_, nummer, benutzer, freigabe, rel, modus):
    nachricht = "\n".join([str(nummer), str(benutzer), str(freigabe), str(rel), str(modus)]).encode("utf-8")
    return hmac.new(passwort_.encode("utf-8"), nachricht, hashlib.sha256).hexdigest()


def rechte(datei, modus=""):
    """Rechte einer Datei in einer Freigabe lesen (modus leer) oder setzen („755“).
    → {"modus": "755", "besitzer", "gruppe"}; ServerFehler mit verständlicher Meldung."""
    ort = ort_in_freigabe(datei)
    if ort is None:
        raise ServerFehler(tr("Die Datei liegt nicht auf dem Gibeon Server."))
    freigabe, rel = ort
    v = verbindung()
    pw = passwort(v["host"], v["benutzer"])
    if not pw:
        raise ServerFehler(tr("Das Passwort fehlt im Schlüsselbund – bitte in der Systemsteuerung neu verbinden."))
    nummer = _center(v["host"], "/api/dateibrowser/nummer").get("nummer", "")
    return _center(v["host"], "/api/dateibrowser/rechte", {
        "benutzer": v["benutzer"], "freigabe": freigabe, "pfad": rel, "modus": modus, "nummer": nummer,
        "signatur": signatur(pw, nummer, v["benutzer"], freigabe, rel, modus)})
