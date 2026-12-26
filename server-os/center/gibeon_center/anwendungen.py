"""Anwendungen im Shop: fertige Web-Programme mit einem Klick als eigene Webseite einrichten.

Anders als Erweiterungen sind das keine Systempakete: Die Anwendung wird von GitHub geholt, als
PHP-Webseite mit eigener MariaDB-Datenbank angelegt und ohne Browser-Installer eingerichtet.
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
import urllib.request

from . import db as dbmod
from . import sites
from .util import AUFTRAEGE, DRY, ETC, STATE, Fehler, web_kennzeichnen

HIER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "anwendungen")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

KATALOG = [
    {"id": "klassik-neo-forum", "name": "Klassik Neo Forum", "kurz": "KN", "art": tr("Anwendungen"),
     "quelle": "https://github.com/markuspinkall-ux/klassik-neo-forum",
     "braucht": "php",
     # Ordner, die das Forum per .htaccess sperrt – Caddy liest keine .htaccess, also sperrt Caddy sie
     "gesperrt": ["/app/*", "/install/*", "/install.php", "/config.php", "/.git*", "/README.md"],
     "einrichten": "klassik-neo-forum-einrichten.php",
     # beim Aktualisieren bleiben diese Dateien der Installation stehen (Zugangsdaten zur Datenbank)
     "behalten": ["config.php"],
     # Anmelde-Sitzungen: php-fpm muss hier schreiben dürfen (sonst klappt keine Anmeldung)
     "beschreibbar": ["app/storage/sessions"],
     # neueste Version auf GitHub (für „Neue Version verfügbar“)
     "version_url": "https://raw.githubusercontent.com/markuspinkall-ux/klassik-neo-forum/main/app/bootstrap.php",
     "text": tr("Eigenes Forum im Look der Gibeon-OS-Webseite, mit Profilbildern, Rängen, Moderatoren, Admin-Kontrollzentrum und einem Bot, der die Neuerungen ankündigt.")},
]

_NACH_ID = {e["id"]: e for e in KATALOG}


def eintrag(aid):
    return _NACH_ID.get(aid)


def php_benutzer():
    """Unter welchem Benutzer php-fpm die Webseiten ausführt (www.conf, sonst „apache“)."""
    try:
        with open(os.path.join(ETC, "php-fpm.d", "www.conf"), encoding="utf-8") as f:
            m = re.search(r"^\s*user\s*=\s*(\S+)", f.read(), re.M)
            return m.group(1) if m else "apache"
    except OSError:
        return "apache"


def php_ordner(a, ordner):
    """Ordner, in die die Anwendung selbst schreibt (z. B. Anmelde-Sitzungen des Forums), php-fpm geben."""
    for rel in a.get("beschreibbar", []):
        pfad = os.path.join(ordner, rel)
        os.makedirs(pfad, exist_ok=True)
        if DRY:
            continue
        try:
            import pwd
            pw = pwd.getpwnam(php_benutzer())
        except KeyError:
            continue
        for wurzel, unter, dateien in os.walk(pfad):
            os.chown(wurzel, pw.pw_uid, pw.pw_gid)
            os.chmod(wurzel, 0o700)
            for d in dateien:
                os.chown(os.path.join(wurzel, d), pw.pw_uid, pw.pw_gid)


def installationen(a):
    return [s for s in sites.lade() if s.get("anwendung") == a["id"]]


def version(a, s):
    try:
        with open(os.path.join(sites._ordner(s["name"]), "app", "bootstrap.php"), encoding="utf-8") as f:
            m = re.search(r"APP_VERSION\s*=\s*'([^']+)'", f.read())
        return m.group(1) if m else ""
    except OSError:
        return ""


_NEUESTE = {}


def neueste_version(a):
    """Version auf GitHub – höchstens einmal pro Stunde nachgesehen; ohne Netz einfach leer."""
    url = a.get("version_url")
    if not url or DRY:
        return ""
    stand, wert = _NEUESTE.get(a["id"], (0, ""))
    if time.time() - stand < 3600:
        return wert
    try:
        with urllib.request.urlopen(url, timeout=4) as r:
            m = re.search(r"APP_VERSION\s*=\s*'([^']+)'", r.read(200000).decode("utf-8", "replace"))
        wert = m.group(1) if m else ""
    except Exception:  # noqa: BLE001 – kein Netz/GitHub weg: dann eben ohne Hinweis
        wert = wert or ""
    _NEUESTE[a["id"]] = (time.time(), wert)
    return wert


def _neuer(v_neu, v_alt):
    def teile(v):
        return [int(x) for x in re.findall(r"\d+", v)]
    return bool(v_neu and v_alt) and teile(v_neu) > teile(v_alt)


def liste():
    ergebnis = []
    for a in KATALOG:
        drin = installationen(a)
        ergebnis.append({
            "id": a["id"], "name": a["name"], "kurz": a["kurz"], "art": a["art"], "text": a["text"],
            "installiert": bool(drin), "grund": False, "version": version(a, drin[0]) if drin else "",
            "braucht": a["braucht"], "anwendung": True, "aktualisierbar": True,
            "neu": (lambda n: n if drin and _neuer(n, version(a, drin[0])) else "")(neueste_version(a) if drin else ""),
            "adressen": [{"adresse": s["adresse"], "https": s.get("https", True)} for s in drin],
        })
    return ergebnis


def _pruefe_angaben(daten):
    seiten = sites.lade()
    eltern = str(daten.get("eltern", "")).strip()
    pfad = str(daten.get("pfad", "")).strip().strip("/").lower()
    if eltern:
        # Unterordner einer vorhandenen Webseite, z. B. creaos.duckdns.org/forum – keine eigene Adresse nötig
        e = next((x for x in seiten if x["name"] == eltern), None)
        if not e or not sites.unterordner_moeglich(e):
            raise Fehler(tr("Diese Webseite kann keine Anwendung in einem Unterordner aufnehmen."))
        if not sites.PFAD_RE.match(pfad):
            raise Fehler(tr("Der Unterordner darf nur Kleinbuchstaben, Ziffern und Bindestriche enthalten (z. B. forum)."))
        adresse = f"{e['adresse']}/{pfad}"
    else:
        adresse = sites._adresse_ok(str(daten.get("adresse", "")).strip())
    if any(s["adresse"] == adresse for s in seiten):
        raise Fehler(tr("Für diese Adresse gibt es schon eine Webseite."))
    admin = str(daten.get("admin", "")).strip()
    email = str(daten.get("email", "")).strip()
    passwort = str(daten.get("passwort", ""))
    forum = str(daten.get("forum", "")).strip()[:100] or "Community"
    if not 3 <= len(admin) <= 40:
        raise Fehler(tr("Der Admin-Benutzername braucht 3 bis 40 Zeichen."))
    if not EMAIL_RE.match(email):
        raise Fehler(tr("Bitte eine gültige Admin-E-Mail angeben."))
    if len(passwort) < 8:
        raise Fehler(tr("Das Admin-Passwort braucht mindestens 8 Zeichen."))
    return {"adresse": adresse, "admin": admin, "email": email, "passwort": passwort, "forum": forum,
            "https": bool(daten.get("https", True)), "eltern": eltern, "pfad": pfad}


def installiere(aid, daten, php_schritte):
    """php_schritte: Schritte, die PHP nachinstallieren (leer, wenn PHP schon da ist)."""
    a = eintrag(aid)
    angaben = _pruefe_angaben(daten or {})
    download = os.path.join(STATE, "downloads", aid)

    def holen(log):
        shutil.rmtree(download, ignore_errors=True)
        os.makedirs(os.path.dirname(download), exist_ok=True)
        log(tr("{v0} wird von GitHub geladen …", v0=a["name"]) + "\n")
        if DRY:
            os.makedirs(os.path.join(download, "install"), exist_ok=True)
            with open(os.path.join(download, "index.php"), "w", encoding="utf-8") as f:
                f.write("<?php\n")
            return
        p = subprocess.run(["git", "clone", "--depth", "1", a["quelle"], download],
                           capture_output=True, text=True, timeout=600)
        if p.returncode != 0:
            raise Fehler(tr("Download fehlgeschlagen: ") + (p.stdout + p.stderr).strip()[-400:])

    def einrichten(log):
        wo = ({"eltern": angaben["eltern"], "pfad": angaben["pfad"]} if angaben["eltern"]
              else {"adresse": angaben["adresse"], "https": angaben["https"]})
        s = sites.anlegen({"art": "php", **wo, "datenbank": True, "anwendung": a["id"], "gesperrt": a["gesperrt"]})
        ordner = sites._ordner(s["name"])
        log(tr("Webseite {v0} angelegt.", v0=s["adresse"]) + "\n")
        try:
            # Beispielseite weg, Anwendung hinein (ohne Git-Verwaltungsdaten)
            for name in os.listdir(ordner):
                pfad = os.path.join(ordner, name)
                shutil.rmtree(pfad) if os.path.isdir(pfad) else os.unlink(pfad)
            shutil.copytree(download, ordner, dirs_exist_ok=True, ignore=shutil.ignore_patterns(".git", ".github"))
            log(tr("Dateien kopiert nach {v0}.", v0=ordner) + "\n")
            eingabe = json.dumps({
                "db": {"name": s["datenbank"]["name"], "user": s["datenbank"]["benutzer"], "pass": s["datenbank"]["passwort"]},
                "forum": angaben["forum"],
                "admin": {"name": angaben["admin"], "email": angaben["email"], "pass": angaben["passwort"]},
            })
            if not DRY:
                p = subprocess.run(["php", os.path.join(HIER, a["einrichten"]), ordner], input=eingabe,
                                   capture_output=True, text=True, timeout=300)
                log(p.stdout)
                if p.returncode != 0:
                    raise Fehler(p.stderr.strip()[-600:] or tr("Einrichtung fehlgeschlagen."))
            # Der Browser-Installer wird nicht mehr gebraucht und darf nicht offen herumliegen
            try:
                os.unlink(os.path.join(ordner, "install.php"))
            except FileNotFoundError:
                pass
            sites._besitzer(ordner)
            php_ordner(a, ordner)
            web_kennzeichnen(ordner)
        except BaseException:
            log(tr("Fehler – die halb eingerichtete Webseite wird wieder entfernt.") + "\n")
            sites.loeschen(s["name"], dateien_loeschen=True)
            try:
                dbmod.loesche_datenbank(s["datenbank"]["name"])
                dbmod.loesche_benutzer(s["datenbank"]["benutzer"])
            except Exception:  # noqa: BLE001 – Aufräumen darf den eigentlichen Fehler nicht verdecken
                pass
            raise
        finally:
            shutil.rmtree(download, ignore_errors=True)
        schema = "https" if s.get("https") else "http"
        log("\n" + tr("Fertig! Das Forum ist unter {v0} erreichbar. Melde dich dort als „{v1}“ an.",
                      v0=f"{schema}://{s['adresse']}", v1=angaben["admin"]) + "\n")

    schritte = list(php_schritte) + [holen, einrichten]
    return AUFTRAEGE.starte(tr("{v0} installieren", v0=a["name"]), schritte, paket=bool(php_schritte))


def aktualisiere(aid):
    """Neueste Version von GitHub über die Installation(en) legen – Datenbank, Beiträge und Zugangsdaten
    bleiben. Neue Tabellen legt die Anwendung beim ersten Aufruf selbst an."""
    a = eintrag(aid)
    return AUFTRAEGE.starte(tr("{v0} aktualisieren", v0=a["name"]), aktualisier_schritte(aid))


def aktualisier_schritte(aid, nur=None):
    """Die Schritte zum Aktualisieren – nur: nur diese Installationen (z. B. das Forum einer Webseite)."""
    a = eintrag(aid)
    drin = [s for s in installationen(a) if nur is None or s["name"] in nur]
    if not drin:
        raise Fehler(tr("{v0} ist nicht installiert.", v0=a["name"]))
    download = os.path.join(STATE, "downloads", aid)

    def holen(log):
        shutil.rmtree(download, ignore_errors=True)
        os.makedirs(os.path.dirname(download), exist_ok=True)
        log(tr("{v0} wird von GitHub geladen …", v0=a["name"]) + "\n")
        if DRY:
            os.makedirs(os.path.join(download, "assets"), exist_ok=True)
            for rel in ("index.php", "install.php", "config.php", "assets/neu.css"):
                with open(os.path.join(download, rel), "w", encoding="utf-8") as f:
                    f.write("neu\n")
            return
        p = subprocess.run(["git", "clone", "--depth", "1", a["quelle"], download],
                           capture_output=True, text=True, timeout=600)
        if p.returncode != 0:
            raise Fehler(tr("Download fehlgeschlagen: ") + (p.stdout + p.stderr).strip()[-400:])

    def drueber(log):
        try:
            behalten = set(a.get("behalten", []))
            for s in drin:
                ordner = sites._ordner(s["name"])
                for wurzel, ordner_liste, dateien in os.walk(download):
                    ordner_liste[:] = [o for o in ordner_liste if o not in (".git", ".github")]
                    rel = os.path.relpath(wurzel, download)
                    for d in dateien:
                        r = os.path.normpath(os.path.join(rel, d))
                        if r in behalten or r == "install.php":
                            continue
                        ziel = os.path.join(ordner, r)
                        os.makedirs(os.path.dirname(ziel), exist_ok=True)
                        shutil.copy2(os.path.join(wurzel, d), ziel)
                sites._besitzer(ordner)
                php_ordner(a, ordner)
                web_kennzeichnen(ordner)
                log(tr("{v0} aktualisiert ({v1}).", v0=s["adresse"], v1=version(a, s) or "?") + "\n")
        finally:
            shutil.rmtree(download, ignore_errors=True)

    return [holen, drueber]


def entferne(aid):
    a = eintrag(aid)
    drin = installationen(a)
    if not drin:
        raise Fehler(tr("{v0} ist nicht installiert.", v0=a["name"]))

    def weg(log):
        for s in drin:
            sites.loeschen(s["name"], dateien_loeschen=True)
            log(tr("Webseite {v0} mit allen Dateien entfernt.", v0=s["adresse"]) + "\n")
            if s.get("datenbank"):
                log(tr("Die Datenbank {v0} bleibt erhalten (unter „Datenbanken“ löschbar).", v0=s["datenbank"]["name"]) + "\n")
    return AUFTRAEGE.starte(tr("{v0} entfernen", v0=a["name"]), [weg])
