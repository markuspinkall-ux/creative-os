"""Server-Verknüpfungen für „Dateien“: FTP, FTPS und SFTP wie ein Laufwerk.

Eingehängt wird über gvfs (``gio mount``). Der Server ist danach ein ganz normaler Ordner unter
/run/user/…/gvfs – Hineinziehen, Umbenennen, Löschen und Rechte setzen laufen über dieselben Wege
wie bei lokalen Dateien. Das Passwort liegt im Schlüsselbund (secret-tool), nicht in der Datei.
Löst das frühere FTP-Programm ab; dessen gespeicherte Server werden einmalig übernommen.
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
import uuid
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

PROTOKOLLE = {"sftp": 22, "ftps": 21, "ftp": 21}
NAMEN = {"sftp": "SFTP", "ftps": "FTPS", "ftp": "FTP"}


class VerbindungsFehler(Exception):
    pass


def _config_dir():
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "creative-os"


def _datei():
    return _config_dir() / "server-verknuepfungen.json"


def _gvfs_dir():
    runtime = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    return Path(runtime) / "gvfs"


# ---- Speichern ------------------------------------------------------------------------------------
def _gueltig(v):
    return (isinstance(v, dict) and v.get("protokoll") in PROTOKOLLE and isinstance(v.get("host"), str)
            and v["host"] and isinstance(v.get("port"), int) and isinstance(v.get("benutzer"), str)
            and isinstance(v.get("id"), str) and isinstance(v.get("name"), str))


def _alte_server():
    """Gespeicherte Server des früheren FTP-Programms (~/.config/creative-os/ftp/servers.json)."""
    try:
        alt = json.loads((_config_dir() / "ftp" / "servers.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    out = []
    for name, e in (alt.items() if isinstance(alt, dict) else []):
        if not isinstance(e, dict):
            continue
        proto = str(e.get("protocol", "")).lower()
        if proto not in PROTOKOLLE or not isinstance(e.get("host"), str) or not e["host"]:
            continue
        port = e.get("port") if isinstance(e.get("port"), int) else PROTOKOLLE[proto]
        out.append({"id": uuid.uuid4().hex, "name": str(name), "protokoll": proto, "host": e["host"],
                    "port": port, "benutzer": str(e.get("user", "")), "ordner": ""})
    return out


def laden():
    """Alle Verknüpfungen (beim ersten Mal mit den Servern aus dem alten FTP-Programm)."""
    try:
        daten = json.loads(_datei().read_text(encoding="utf-8"))
    except FileNotFoundError:
        daten = {"verknuepfungen": _alte_server()}
        if daten["verknuepfungen"]:
            try:
                _schreiben(daten["verknuepfungen"])
            except OSError:
                pass
    except (OSError, ValueError):
        return []
    liste = daten.get("verknuepfungen", []) if isinstance(daten, dict) else []
    return [v for v in liste if _gueltig(v)]


def _schreiben(liste):
    ziel = _datei()
    ziel.parent.mkdir(parents=True, exist_ok=True)
    tmp = ziel.with_suffix(".tmp")
    tmp.write_text(json.dumps({"verknuepfungen": liste}, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(ziel)


def finden(vid):
    return next((v for v in laden() if v["id"] == vid), None)


def pruefen(name, protokoll, host, port, benutzer, ordner=""):
    """Eingaben prüfen und als Verknüpfung (noch ohne Speichern) zurückgeben."""
    protokoll = (protokoll or "").lower()
    if protokoll not in PROTOKOLLE:
        raise VerbindungsFehler(tr("Bitte FTP, FTPS oder SFTP wählen."))
    host = (host or "").strip()
    # Wer eine ganze Adresse einfügt (sftp://nutzer@server:2222/www), bekommt sie zerlegt
    if "://" in host:
        teile = urlsplit(host)
        if teile.scheme.lower() in PROTOKOLLE:
            protokoll = teile.scheme.lower()
        benutzer = benutzer or unquote(teile.username or "")
        port = teile.port or port
        ordner = ordner or unquote(teile.path or "")
        host = teile.hostname or ""
    if not host or re.search(r"[\s/@]", host):
        raise VerbindungsFehler(tr("Gib einen Servernamen oder eine IP-Adresse ein (ohne ftp:// davor)."))
    try:
        port = int(port or PROTOKOLLE[protokoll])
    except (TypeError, ValueError):
        port = 0
    if not 0 < port < 65536:
        raise VerbindungsFehler(tr("Der Port muss eine Zahl zwischen 1 und 65535 sein."))
    benutzer = (benutzer or "").strip()
    if not benutzer:
        raise VerbindungsFehler(tr("Bitte einen Benutzernamen eingeben."))
    ordner = "/" + (ordner or "").strip().strip("/") if (ordner or "").strip("/ ") else ""
    return {"id": uuid.uuid4().hex, "name": (name or "").strip() or host, "protokoll": protokoll,
            "host": host, "port": port, "benutzer": benutzer, "ordner": ordner}


def hinzufuegen(v):
    liste = [x for x in laden() if x["id"] != v["id"]]
    liste.append(v)
    _schreiben(liste)


def entfernen(vid):
    v = finden(vid)
    if v:
        aushaengen(v)
        passwort_vergessen(v)
    _schreiben([x for x in laden() if x["id"] != vid])


def url(v, mit_ordner=False):
    """gvfs-Adresse, z. B. sftp://anna@server:2222/ (Port nur, wenn er vom Standard abweicht)."""
    port = "" if v["port"] == PROTOKOLLE[v["protokoll"]] else f":{v['port']}"
    host = f"[{v['host']}]" if ":" in v["host"] else v["host"]
    pfad = quote(v.get("ordner", ""), safe="/") if mit_ordner else ""
    return f"{v['protokoll']}://{quote(v['benutzer'], safe='')}@{host}{port}{pfad}/"


def beschreibung(v):
    return f"{NAMEN[v['protokoll']]} · {v['benutzer']}@{v['host']}"


# ---- Schlüsselbund --------------------------------------------------------------------------------
def _attrs(v):
    return ["gibeon", "server-verknuepfung", "id", v["id"]]


def passwort(v):
    if not shutil.which("secret-tool"):
        return ""
    try:
        r = subprocess.run(["secret-tool", "lookup", *_attrs(v)], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return ""
    return r.stdout.rstrip("\n") if r.returncode == 0 else ""


def passwort_speichern(v, pw):
    if not shutil.which("secret-tool"):
        raise VerbindungsFehler(tr("Der Schlüsselbund fehlt (secret-tool) – das Passwort kann nicht sicher gespeichert werden."))
    r = subprocess.run(["secret-tool", "store", "--label", f"Server {v['name']} ({v['benutzer']}@{v['host']})",
                        *_attrs(v)], input=pw, capture_output=True, text=True, timeout=20)
    if r.returncode != 0:
        raise VerbindungsFehler(tr("Das Passwort ließ sich nicht im Schlüsselbund speichern."))


def passwort_vergessen(v):
    if shutil.which("secret-tool"):
        try:
            subprocess.run(["secret-tool", "clear", *_attrs(v)], capture_output=True, timeout=10)
        except (OSError, subprocess.SubprocessError):
            pass


# ---- Einhängen -------------------------------------------------------------------------------------
def _felder(name):
    art, _, rest = name.partition(":")
    return art, dict(t.split("=", 1) for t in rest.split(",") if "=" in t)


def pfad(v, gvfs=None):
    """Eingehängter Ordner (Wurzel des Servers) oder None – erkennt den gvfs-Ordnernamen,
    etwa „sftp:host=server,port=2222,user=anna“."""
    try:
        eintraege = list((gvfs or _gvfs_dir()).iterdir())
    except OSError:
        return None
    for p in eintraege:
        art, f = _felder(p.name)
        if art != v["protokoll"] or unquote(f.get("host", "")).lower() != v["host"].lower():
            continue
        if "user" in f and unquote(f["user"]) != v["benutzer"]:
            continue
        if int(f.get("port") or PROTOKOLLE[v["protokoll"]]) != v["port"]:
            continue
        return str(p)
    return None


def _ordner_im_mount(v, wurzel):
    """Startordner im eingehängten Server. Bei SFTP zeigt die Wurzel auf „/“ des Servers – ein
    relativer Startordner wie „www“ meint dann meist den im Benutzerordner, ohne Startordner
    geht es (wie bei ssh) gleich in den Benutzerordner."""
    kandidaten = []
    ordner = (v.get("ordner") or "").strip("/")
    heim = Path(wurzel) / "home" / v["benutzer"]
    if ordner:
        if v["protokoll"] == "sftp":
            kandidaten.append(heim / ordner)
        kandidaten.append(Path(wurzel) / ordner)
    elif v["protokoll"] == "sftp":
        kandidaten.append(heim)
    for ziel in kandidaten:
        try:
            if ziel.is_dir():
                return str(ziel)
        except OSError:
            pass
    return wurzel


def _host_bekannt_machen(v):
    """SFTP: Den Server-Schlüssel beim ersten Verbinden merken (wie „Trotzdem verbinden“),
    sonst bricht gio mount an der Rückfrage ab. Ein geänderter Schlüssel bleibt ein Fehler."""
    if not (shutil.which("ssh-keygen") and shutil.which("ssh-keyscan")):
        return
    eintrag = v["host"] if v["port"] == 22 else f"[{v['host']}]:{v['port']}"
    known = Path.home() / ".ssh" / "known_hosts"
    try:
        if known.exists() and subprocess.run(["ssh-keygen", "-F", eintrag, "-f", str(known)],
                                             capture_output=True, timeout=10).returncode == 0:
            return
        r = subprocess.run(["ssh-keyscan", "-T", "8", "-p", str(v["port"]), v["host"]],
                           capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return
    zeilen = [z for z in r.stdout.splitlines() if z and not z.startswith("#")]
    if zeilen:
        known.parent.mkdir(mode=0o700, exist_ok=True)
        with open(known, "a", encoding="utf-8") as f:
            f.write("\n".join(zeilen) + "\n")


def fehlertext(ausgabe):
    """gio-Fehlermeldung in einen verständlichen Satz übersetzen."""
    text = (ausgabe or "").strip()
    klein = text.lower()
    if any(s in klein for s in ("permission denied", "login incorrect", "authentication", "530",
                                "zugriff verweigert", "anmeldung", "password")):
        return tr("Benutzername oder Passwort stimmen nicht.")
    if any(s in klein for s in ("could not resolve", "name or service not known", "unbekannter host",
                                "no route", "network is unreachable", "timed out", "zeitüberschreitung")):
        return tr("Der Server ist nicht erreichbar – Adresse und Netzwerk prüfen.")
    if any(s in klein for s in ("connection refused", "verbindung verweigert")):
        return tr("Der Server lehnt die Verbindung ab – stimmen Protokoll und Port?")
    if "host key" in klein or "identity" in klein:
        return tr("Der Schlüssel des Servers hat sich geändert – aus Sicherheit wird nicht verbunden.")
    if "not supported" in klein or "nicht unterstützt" in klein:
        return tr("Dieses Protokoll wird vom Server nicht unterstützt.")
    zeilen = text.splitlines()
    return tr("Verbindung fehlgeschlagen: {grund}", grund=zeilen[-1][:160] if zeilen else "?")


def einhaengen(v, pw=None):
    """Verbinden und den Ordner zurückgeben, in dem die Dateien des Servers liegen."""
    vorhanden = pfad(v)
    if vorhanden:
        return _ordner_im_mount(v, vorhanden)
    if not shutil.which("gio"):
        raise VerbindungsFehler(tr("gio fehlt – Server lassen sich nicht verbinden."))
    if pw is None:
        pw = passwort(v)
    if v["protokoll"] == "sftp":
        _host_bekannt_machen(v)
    try:
        # Benutzer steht in der Adresse – gio fragt dann nur noch nach dem Passwort
        r = subprocess.run(["gio", "mount", url(v)], input=f"{pw}\n", capture_output=True, text=True, timeout=45)
    except subprocess.TimeoutExpired:
        raise VerbindungsFehler(tr("Der Server antwortet nicht.")) from None
    except OSError as e:
        raise VerbindungsFehler(str(e)) from None
    ziel = pfad(v)
    if not ziel and r.returncode == 0:
        ziel = _lokaler_pfad(url(v))
    if ziel:
        return _ordner_im_mount(v, ziel)
    raise VerbindungsFehler(fehlertext(r.stderr or r.stdout))


def _lokaler_pfad(adresse):
    try:
        r = subprocess.run(["gio", "info", "-a", "standard::name", adresse], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    for z in r.stdout.splitlines():
        if z.startswith("local path:"):
            return z.split(":", 1)[1].strip()
    return None


def aushaengen(v):
    if pfad(v) and shutil.which("gio"):
        try:
            subprocess.run(["gio", "mount", "-u", url(v)], capture_output=True, timeout=20)
        except (OSError, subprocess.SubprocessError):
            pass
    return pfad(v) is None


def zu_link(link):
    """Eine ftp://-, ftps://- oder sftp://-Adresse (z. B. aus dem Browser) einer gespeicherten
    Verknüpfung zuordnen; sonst die Felder für „Server hinzufügen“ liefern."""
    teile = urlsplit(link)
    proto = teile.scheme.lower()
    if proto not in PROTOKOLLE or not teile.hostname:
        return None, None
    felder = {"protokoll": proto, "host": teile.hostname, "port": teile.port or PROTOKOLLE[proto],
              "benutzer": unquote(teile.username or ""), "ordner": unquote(teile.path or "").rstrip("/"),
              "passwort": unquote(teile.password or "")}
    for v in laden():
        if (v["protokoll"], v["host"].lower(), v["port"]) == (proto, felder["host"].lower(), felder["port"]) \
                and (not felder["benutzer"] or felder["benutzer"] == v["benutzer"]):
            return v, felder
    return None, felder
