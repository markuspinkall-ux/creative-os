"""Freigaben: Ordner auf dem Server im Heimnetz teilen (Samba/SMB) – mit Rechten pro Benutzer.

Gibeon OS zeigt die Freigaben im Dateibrowser links unter den Laufwerken. Benutzer der Freigaben
sind eigene Konten ohne Anmeldung am Server (nur Dateizugriff), Passwörter verwaltet Samba.
Die Samba-Einstellungen schreibt das Server Center komplett selbst (smb.conf).
"""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text
import os
import pwd
import re
import shutil

from .util import ETC, SITES_ROOT, STATE, Fehler, lese_json, pruefe_name, run, schreibe_datei, schreibe_json

DATEI = os.path.join(STATE, "freigaben.json")
# Passwörter der Freigabe-Benutzer zum Nachschauen im Server Center (Samba selbst kennt nur den
# Hash). Nur root kann die Datei lesen (0600 in /var/lib/gibeon-server, 0700); das Server Center ist
# nur nach Anmeldung und nur aus dem Heimnetz erreichbar.
PASSWOERTER = os.path.join(STATE, "freigaben-passwoerter.json")
WURZEL = os.environ.get("GIBEON_FREIGABEN", "/var/srv/freigaben")
SMB_CONF = os.path.join(ETC, "samba", "smb.conf")
GRUPPE = "gibeon-freigabe"
RECHTE = ("lesen", "schreiben")
BENUTZER_RE = re.compile(r"^[a-z][a-z0-9-]{0,31}$")
# nur aus dem Heimnetz – wie das Server Center selbst
HEIMNETZ = "127. 10. 172.16.0.0/12 192.168. ::1 fd00::/8 fe80::/10"


# Der www-Ordner (alle Webseiten) als eigene Freigabe „www“: So landet man im Dateibrowser von
# Gibeon OS direkt bei den Homepages. Schreiben läuft über die Gruppe gibeon-web wie beim Server Center.
WWW = "www"
WEB_GRUPPE = "gibeon-web"


def lade():
    daten = lese_json(DATEI, {})
    www = daten.get(WWW) if isinstance(daten.get(WWW), dict) else {}
    return {"benutzer": [b for b in daten.get("benutzer", []) if isinstance(b, str)],
            "freigaben": [f for f in daten.get("freigaben", []) if isinstance(f, dict) and f.get("name")],
            WWW: {"rechte": www.get("rechte") if isinstance(www.get("rechte"), dict) else {}}}


def _www_aktiv(daten):
    return any(r in RECHTE for b, r in daten[WWW]["rechte"].items() if b in daten["benutzer"])


def _speichere(daten):
    schreibe_json(DATEI, daten)


def status():
    daten = lade()
    _, aktiv = run(["systemctl", "is-active", "smb.service"], timeout=10)
    for f in daten["freigaben"]:
        f["pfad"] = os.path.join(WURZEL, f["name"])
    daten[WWW]["pfad"] = SITES_ROOT
    return {**daten, "aktiv": aktiv.strip() == "active", "wurzel": WURZEL}


# ---- Samba-Einstellungen ----------------------------------------------------------------------

def smb_conf(daten):
    """Komplette smb.conf aus den Freigaben – nur Benutzer mit Rechten sehen und öffnen eine Freigabe."""
    zeilen = [
        "# Vom Gibeon Server Center geschrieben – Änderungen hier werden überschrieben.",
        "[global]",
        "   workgroup = WORKGROUP",
        "   server string = Gibeon OS Server",
        "   security = user",
        "   map to guest = Never",
        "   server min protocol = SMB2_10",
        "   access based share enum = yes",
        f"   hosts allow = {HEIMNETZ}",
        "   load printers = no",
        "   printing = bsd",
        "   printcap name = /dev/null",
        "   disable spoolss = yes",
        "   multicast dns register = yes",
        "",
    ]
    for f in daten["freigaben"]:
        rechte = {b: r for b, r in (f.get("rechte") or {}).items() if b in daten["benutzer"] and r in RECHTE}
        alle = sorted(rechte)
        schreiber = sorted(b for b, r in rechte.items() if r == "schreiben")
        zeilen += [
            f"[{f['name']}]",
            f"   path = {os.path.join(WURZEL, f['name'])}",
            f"   comment = {_einzeilig(f.get('beschreibung', ''))}",
            f"   valid users = {' '.join(alle)}" if alle else "   available = no",
            "   read only = yes",
            f"   write list = {' '.join(schreiber)}" if schreiber else "   write list =",
            f"   force group = {GRUPPE}",
            "   create mask = 0664",
            "   directory mask = 2775",
            "",
        ]
    if _www_aktiv(daten):
        rechte = {b: r for b, r in daten[WWW]["rechte"].items() if b in daten["benutzer"] and r in RECHTE}
        schreiber = sorted(b for b, r in rechte.items() if r == "schreiben")
        zeilen += [
            f"[{WWW}]",
            f"   path = {SITES_ROOT}",
            "   comment = Webseiten (www-Ordner)",
            f"   valid users = {' '.join(sorted(rechte))}",
            "   read only = yes",
            f"   write list = {' '.join(schreiber)}" if schreiber else "   write list =",
            # Alles im www-Ordner gehört gibeon-web (Webseiten, Server Center, Caddy/PHP lesen mit).
            # Über die Freigabe als dieser Benutzer arbeiten – sonst ließ sich z. B. eine index.html
            # mit Rechten 644 im Dateibrowser nicht speichern. Wer schreiben darf, regelt write list.
            f"   force user = {WEB_GRUPPE}",
            f"   force group = {WEB_GRUPPE}",
            # Dateien, die per SFTP von jemand anderem kamen, gelten sonst als „schreibgeschützt“ und
            # ließen sich im Dateibrowser nicht löschen
            "   delete readonly = yes",
            "   create mask = 0664",
            "   directory mask = 2775",
            "",
        ]
    return "\n".join(zeilen)


def _einzeilig(text):
    return re.sub(r"[\r\n\[\]]", " ", str(text or ""))[:120].strip()


FIREWALL_NETZE = (("ipv4", "10.0.0.0/8"), ("ipv4", "172.16.0.0/12"), ("ipv4", "192.168.0.0/16"), ("ipv6", "fd00::/8"))


def _firewall_445():
    """Port 445 (Freigaben) fürs Heimnetz öffnen, falls die Regel fehlt. Server, die vor den
    Freigaben installiert wurden, haben sie nicht – das Abbild trägt sie nur bei der Installation ein."""
    geaendert = False
    for fam, netz in FIREWALL_NETZE:
        regel = f'rule family="{fam}" source address="{netz}" port port="445" protocol="tcp" accept'
        code, _ = run(["firewall-cmd", "--permanent", "--query-rich-rule", regel], timeout=20)
        if code != 0:
            run(["firewall-cmd", "--permanent", "--add-rich-rule", regel], timeout=20)
            geaendert = True
    if geaendert:
        run(["firewall-cmd", "--reload"], timeout=60)


def firewall_pruefen():
    """Beim Start des Server Centers: gibt es Freigaben, muss Port 445 im Heimnetz offen sein."""
    try:
        d = lade()
        if d["freigaben"] or _www_aktiv(d):
            _firewall_445()
            # Nach einem Update gelten neue Samba-Einstellungen (z. B. für „www“) sofort
            try:
                with open(SMB_CONF, encoding="utf-8") as fh:
                    alt = fh.read()
            except OSError:
                alt = ""
            if alt != smb_conf(d):
                _anwenden(d)
    except Exception as e:                      # nie den Start des Server Centers verhindern
        print(f"Firewall für Freigaben: {e}", flush=True)
    try:
        from . import sites
        sites.www_einrichten()
    except Exception as e:
        print(f"www-Ordner: {e}", flush=True)


def _anwenden(daten):
    schreibe_datei(SMB_CONF, smb_conf(daten), 0o644)
    if _www_aktiv(daten):
        # SELinux: Samba darf die Webseiten (httpd-Dateien) nur mit diesem Schalter freigeben
        code, out = run(["getsebool", "samba_export_all_rw"], timeout=20)
        if code == 0 and "--> on" not in out:
            run(["setsebool", "-P", "samba_export_all_rw", "on"], timeout=300)
    if daten["freigaben"] or _www_aktiv(daten):
        _firewall_445()
        run(["systemctl", "enable", "--now", "smb.service"], timeout=60)
        run(["systemctl", "reload-or-restart", "smb.service"], timeout=60)
    else:
        run(["systemctl", "disable", "--now", "smb.service"], timeout=60)


# ---- Freigaben ----------------------------------------------------------------------------

def anlegen(b):
    daten = lade()
    name = pruefe_name(b.get("name"), tr("Name der Freigabe"))
    if any(f["name"] == name for f in daten["freigaben"]):
        raise Fehler(tr("Eine Freigabe „{name}“ gibt es schon.", name=name), 409)
    if name in ("global", "homes", "printers", "ipc", "benutzer", WWW):
        raise Fehler(tr("Dieser Name ist bei Samba reserviert."))
    pfad = os.path.join(WURZEL, name)
    os.makedirs(pfad, exist_ok=True)
    run(["chgrp", GRUPPE, pfad])
    os.chmod(pfad, 0o2775)
    run(["chcon", "-R", "-t", "samba_share_t", pfad], timeout=120)   # SELinux: Samba darf hinein
    daten["freigaben"].append({"name": name, "beschreibung": _einzeilig(b.get("beschreibung", "")),
                               "rechte": _rechte(b.get("rechte"), daten["benutzer"])})
    _speichere(daten)
    _anwenden(daten)
    return status()


def _rechte(werte, benutzer):
    if not isinstance(werte, dict):
        return {}
    return {b: r for b, r in werte.items() if b in benutzer and r in RECHTE}


def aendern(name, b):
    daten = lade()
    if name == WWW:                               # www-Ordner: nur Rechte
        if "rechte" in b:
            daten[WWW]["rechte"] = _rechte(b["rechte"], daten["benutzer"])
        _speichere(daten)
        _anwenden(daten)
        return status()
    f = next((f for f in daten["freigaben"] if f["name"] == name), None)
    if not f:
        raise Fehler(tr("Freigabe nicht gefunden."), 404)
    if "beschreibung" in b:
        f["beschreibung"] = _einzeilig(b["beschreibung"])
    if "rechte" in b:
        f["rechte"] = _rechte(b["rechte"], daten["benutzer"])
    _speichere(daten)
    _anwenden(daten)
    return status()


def loeschen(name, dateien=False):
    daten = lade()
    if not any(f["name"] == name for f in daten["freigaben"]):
        raise Fehler(tr("Freigabe nicht gefunden."), 404)
    daten["freigaben"] = [f for f in daten["freigaben"] if f["name"] != name]
    _speichere(daten)
    _anwenden(daten)
    if dateien:
        pfad = os.path.join(WURZEL, pruefe_name(name))
        if os.path.isdir(pfad):
            shutil.rmtree(pfad)
    return status()


# ---- Benutzer (nur für Freigaben, keine Anmeldung am Server) ------------------------------------

def _pruefe_benutzer(name):
    if not isinstance(name, str) or not BENUTZER_RE.match(name):
        raise Fehler(tr("Benutzername: Kleinbuchstaben, Ziffern und Bindestriche, mit einem Buchstaben am Anfang."))
    return name


def benutzer_speichern(b):
    """Neuen Benutzer anlegen oder das Passwort eines vorhandenen ändern."""
    daten = lade()
    name = _pruefe_benutzer(b.get("name"))
    passwort = b.get("passwort")
    if not isinstance(passwort, str) or len(passwort) < 8:
        raise Fehler(tr("Das Passwort braucht mindestens 8 Zeichen."))
    if "\n" in passwort:
        raise Fehler(tr("Das Passwort darf keinen Zeilenumbruch enthalten."))
    neu = name not in daten["benutzer"]
    if neu:
        try:
            pwd.getpwnam(name)
            vorhanden = True
        except KeyError:
            vorhanden = False
        if vorhanden:
            raise Fehler(tr("„{name}“ ist schon ein Konto des Servers – bitte einen anderen Namen wählen.", name=name), 409)
        run(["useradd", "--system", "--no-create-home", "--gid", GRUPPE, "--shell", "/usr/sbin/nologin",
             "--comment", "Gibeon Freigaben", name], check=True)
    code, out = run(["smbpasswd", "-s", "-a", name], input_text=f"{passwort}\n{passwort}\n")
    if code != 0:
        if neu:
            run(["userdel", name])
        raise Fehler(tr("Samba hat das Passwort nicht angenommen: {grund}", grund=out.strip()[-200:]), 500)
    run(["smbpasswd", "-e", name])
    pw = lese_json(PASSWOERTER, {})
    pw[name] = passwort
    schreibe_json(PASSWOERTER, pw)
    if neu:
        daten["benutzer"].append(name)
        daten["benutzer"].sort()
        _speichere(daten)
    return status()


def benutzer_passwort(name):
    """Passwort eines Freigabe-Benutzers zum Anzeigen (None, wenn es vor dieser Funktion gesetzt wurde)."""
    if name not in lade()["benutzer"]:
        raise Fehler(tr("Benutzer nicht gefunden."), 404)
    pw = lese_json(PASSWOERTER, {}).get(name)
    return {"name": name, "passwort": pw if isinstance(pw, str) else None}


def benutzer_loeschen(name):
    daten = lade()
    if name not in daten["benutzer"]:
        raise Fehler(tr("Benutzer nicht gefunden."), 404)
    run(["smbpasswd", "-x", name])
    run(["userdel", name])
    pw = lese_json(PASSWOERTER, {})
    if pw.pop(name, None) is not None:
        schreibe_json(PASSWOERTER, pw)
    daten["benutzer"].remove(name)
    for f in daten["freigaben"]:
        (f.get("rechte") or {}).pop(name, None)
    _speichere(daten)
    _anwenden(daten)
    return status()
