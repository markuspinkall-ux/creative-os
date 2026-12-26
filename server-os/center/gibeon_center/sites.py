"""Webseiten: Caddy verteilt alle Anfragen nach Adresse.

Arten:  statisch | php | python | node  (liegen auf dem Server unter /var/srv/sites/<name>)
        weiterleitung                   (z. B. an „Mein Server“ auf dem Hauptrechner)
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
import time

from . import db as dbmod
from .util import AUFTRAEGE, web_kennzeichnen, ETC, SITES_ROOT, STATE, DOMAIN_RE, DRY, Fehler, lese_json, pruefe_name, run, schreibe_datei, schreibe_json

DATEI = os.path.join(STATE, "webseiten.json")
CADDY_DIR = os.path.join(ETC, "caddy", "Caddyfile.d")
CADDY_DATEI = os.path.join(CADDY_DIR, "gibeon-webseiten.caddyfile")
SYSTEMD_DIR = os.path.join(ETC, "systemd", "system")
ARTEN = ("statisch", "php", "python", "node", "weiterleitung")
APP_USER = "gibeon-web"
START_PORT = 9100
STANDARD_START = {"python": "python3 app.py", "node": "node server.js"}

BEISPIEL = {
    "statisch": ("index.html", "<!doctype html>\n<html lang=\"de\"><meta charset=\"utf-8\"><title>{adr}</title>\n"
                 "<body style=\"font-family:sans-serif;background:#eef0f8;color:#1b1f3a;display:grid;place-items:center;height:100vh;margin:0\">\n"
                 "<h1>{adr} läuft auf Gibeon OS Server</h1></body></html>\n"),
    "php": ("index.php", "<?php\necho '<h1>{adr} läuft auf Gibeon OS Server</h1>';\necho '<p>PHP ' . PHP_VERSION . '</p>';\n"),
    "python": ("app.py", "import os\nfrom http.server import BaseHTTPRequestHandler, HTTPServer\n\n\n"
               "class Seite(BaseHTTPRequestHandler):\n    def do_GET(self):\n        self.send_response(200)\n"
               "        self.send_header('Content-Type', 'text/html; charset=utf-8')\n        self.end_headers()\n"
               "        self.wfile.write('<h1>{adr} läuft mit Python</h1>'.encode())\n\n\n"
               "HTTPServer(('127.0.0.1', int(os.environ['PORT'])), Seite).serve_forever()\n"),
    "node": ("server.js", "const http = require('http');\n"
             "http.createServer((req, res) => {{\n  res.writeHead(200, {{'Content-Type': 'text/html; charset=utf-8'}});\n"
             "  res.end('<h1>{adr} läuft mit Node.js</h1>');\n}}).listen(process.env.PORT, '127.0.0.1');\n"),
}


def lade():
    return lese_json(DATEI, [])


def _speichere(seiten):
    schreibe_json(DATEI, seiten)


PFAD_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,30}$")


def _ordner(name, seiten=None):
    """Ordner einer Webseite. Eine Anwendung im Unterordner (z. B. creaos.duckdns.org/forum) liegt im
    Ordner ihrer Eltern-Webseite – so stimmen die Adressen, die PHP sieht, ohne jede Umschreibung."""
    for s in (lade() if seiten is None else seiten):
        if s.get("name") == name and s.get("eltern"):
            return os.path.join(SITES_ROOT, s["eltern"], s["pfad"])
    return os.path.join(SITES_ROOT, name)


def unterordner_moeglich(s):
    """Nur Webseiten mit eigenen Dateien (statisch oder PHP) können Anwendungen in Unterordnern tragen."""
    return s.get("art") in ("statisch", "php") and not s.get("eltern")


def _adresse_ok(adr):
    if not isinstance(adr, str) or not DOMAIN_RE.match(adr) or ".." in adr or adr.startswith((".", "-")):
        raise Fehler(tr("Die Adresse sieht ungültig aus (z. B. meine-seite.duckdns.org)."))
    return adr.lower()


def _ziel_ok(ziel):
    ziel = (ziel or "").strip()
    if ziel.startswith(("http://", "https://")):
        rest = ziel.split("://", 1)[1]
    else:
        rest = ziel
    if not rest or not DOMAIN_RE.match(rest.rstrip("/")):
        raise Fehler(tr("Ziel bitte als Adresse mit Port angeben, z. B. 192.168.4.35:80."))
    return ziel.rstrip("/")


def _domains_ok(liste):
    """Eigene Domains einer Webseite (z. B. meine-seite.de, www.meine-seite.de) – höchstens 10."""
    if isinstance(liste, str):
        liste = re.split(r"[\s,;]+", liste)
    aus = []
    for d in liste or []:
        d = str(d).strip().lower().rstrip(".")
        if d.startswith(("http://", "https://")):
            d = d.split("://", 1)[1].split("/", 1)[0]
        if not d:
            continue
        d = _adresse_ok(d)
        if d not in aus:
            aus.append(d)
    if len(aus) > 10:
        raise Fehler(tr("Höchstens 10 eigene Domains pro Webseite."))
    return aus


def haupt_adresse(s):
    """Die Adresse, unter der Besucher die Seite sehen: die erste eigene Domain, wenn „umleiten“ an ist."""
    if s.get("domains") and s.get("umleiten"):
        return s["domains"][0]
    return s["adresse"]


def caddy_block(s, kinder=()):
    """Ein Abschnitt der Caddy-Einstellungen für eine Webseite (mit ihren Anwendungen in Unterordnern).
    Eigene Domains hören mit; mit „umleiten“ landen Besucher der Server-Adresse auf der ersten eigenen
    Domain – oben im Browser steht dann nur noch die eigene Domain."""
    alle = [s["adresse"]] + [d for d in s.get("domains", []) if d != s["adresse"]]
    adr = ", ".join(alle if s.get("https") else [f"http://{a}" for a in alle])
    zeilen = [f"{adr} {{", "\tencode zstd gzip",
              "\t# App „Gibeon Remote“: PCs im Heimnetz von unterwegs wecken (Server Center)",
              "\treverse_proxy /gibeon-remote/* 127.0.0.1:8770"]
    haupt = haupt_adresse(s)
    if haupt != s["adresse"]:
        zeilen.append(f"\t@nicht_haupt not host {haupt}")
        zeilen.append(f"\tredir @nicht_haupt {'https' if s.get('https') else 'http'}://{haupt}{{uri}} 308")
    art = s["art"]
    if art == "weiterleitung":
        zeilen.append(f"\treverse_proxy {s['ziel']}")
    elif art in ("python", "node"):
        zeilen.append(f"\treverse_proxy 127.0.0.1:{s['port']}")
    else:
        zeilen.append(f"\troot * {_ordner(s['name'])}")
        if s.get("gesperrt"):
            # Anwendungen aus dem Shop: interne Ordner sperren (Caddy liest keine .htaccess)
            zeilen.append("\t@gesperrt path " + " ".join(s["gesperrt"]))
            zeilen.append("\trespond @gesperrt 404")
        for k in kinder:
            pfad = "/" + k["pfad"]
            marke = "unter_" + k["pfad"].replace("-", "_")
            zeilen.append(f"\tredir {pfad} {pfad}/ 308")
            if k.get("gesperrt"):
                zeilen.append(f"\t@{marke} path " + " ".join(pfad + g for g in k["gesperrt"]))
                zeilen.append(f"\trespond @{marke} 404")
            if k.get("art") == "php" and art != "php":
                zeilen.append(f"\tphp_fastcgi {pfad}/* unix//run/php-fpm/www.sock")
        if art == "php":
            zeilen.append("\tphp_fastcgi unix//run/php-fpm/www.sock")
        zeilen.append("\tfile_server")
    zeilen.append("\tlog")
    zeilen.append("}")
    return "\n".join(zeilen) + "\n"


def caddyfile(seiten):
    kopf = "# Von Gibeon Server Center erzeugt – Änderungen bitte über „Webseiten“.\n\n"
    kinder = {}
    for k in seiten:
        if k.get("eltern"):
            kinder.setdefault(k["eltern"], []).append(k)
    return kopf + "\n".join(caddy_block(s, kinder.get(s["name"], ())) for s in seiten
                             if s.get("aktiv", True) and not s.get("eltern"))


def app_unit(s):
    befehl = s.get("start") or STANDARD_START[s["art"]]
    if "\n" in befehl or "\r" in befehl:
        raise Fehler(tr("Der Startbefehl muss in eine Zeile passen."))
    befehl = befehl.replace("\\", "\\\\").replace('"', '\\"').replace("%", "%%")
    return (
        "[Unit]\n"
        f"Description=Gibeon Webseite {s['adresse']}\n"
        "After=network-online.target mariadb.service\n\n"
        "[Service]\n"
        f"User={APP_USER}\nGroup={APP_USER}\n"
        f"WorkingDirectory={_ordner(s['name'])}\n"
        f"Environment=PORT={s['port']}\n"
        f"ExecStart=/bin/sh -c \"{befehl}\"\n"
        "Restart=on-failure\nRestartSec=3\n"
        "NoNewPrivileges=yes\nProtectSystem=strict\nProtectHome=yes\nPrivateTmp=yes\n"
        f"ReadWritePaths={_ordner(s['name'])}\n\n"
        "[Install]\nWantedBy=multi-user.target\n"
    )


def _unit_name(s):
    return f"gibeon-webseite-{s['name']}.service"


def _uebernehme_caddy(seiten):
    """Schreibt die Caddy-Einstellungen, prüft sie und lädt Caddy neu. Bei Fehlern bleibt der alte Stand."""
    try:
        with open(CADDY_DATEI, encoding="utf-8") as f:
            alt = f.read()
    except FileNotFoundError:
        alt = None
    schreibe_datei(CADDY_DATEI, caddyfile(seiten), 0o644)
    rc, out = run(["caddy", "validate", "--config", os.path.join(ETC, "caddy", "Caddyfile"), "--adapter", "caddyfile"], timeout=60)
    if rc != 0:
        if alt is None:
            os.unlink(CADDY_DATEI)
        else:
            schreibe_datei(CADDY_DATEI, alt, 0o644)
        raise Fehler(tr("Caddy hat die Einstellung abgelehnt: ") + out.strip()[-400:])
    run(["systemctl", "reload-or-restart", "caddy"], timeout=60)


def _freier_port(seiten):
    belegt = {s.get("port") for s in seiten}
    port = START_PORT
    while port in belegt:
        port += 1
    return port


def _besitzer(pfad):
    if DRY:
        return
    try:
        pw = pwd.getpwnam(APP_USER)
    except KeyError:
        return
    for wurzel, ordner, dateien in os.walk(pfad):
        os.chown(wurzel, pw.pw_uid, pw.pw_gid)
        for d in dateien:
            os.chown(os.path.join(wurzel, d), pw.pw_uid, pw.pw_gid)


def _gruppe_beschreibbar(pfad):
    """Webseiten-Ordner für die Gruppe gibeon-web beschreibbar machen (setgid + Standard-ACL):
    Administratoren in dieser Gruppe laden per SFTP hoch, die Webseite selbst (gibeon-web) liest
    und schreibt dieselben Dateien – egal wer sie angelegt hat."""
    if DRY:
        return
    for wurzel, ordner, _ in os.walk(pfad):
        try:
            os.chmod(wurzel, 0o2775)
        except OSError:
            pass
    run(["setfacl", "-R", "-m", f"g:{APP_USER}:rwX", "-m", f"d:g:{APP_USER}:rwX", "-m", "d:m::rwX", pfad], timeout=120)


def www_einrichten():
    """Ordner „www“ im Home-Ordner jedes Administrators (zeigt auf die Webseiten), damit FTP-/SFTP-
    Programme die Webseiten finden; Administratoren kommen in die Gruppe gibeon-web und dürfen dort
    schreiben. Läuft beim Start des Server Centers – auch für Server, die vorher installiert wurden."""
    if DRY:
        return
    import grp
    try:
        web = pwd.getpwnam(APP_USER)
        admins = grp.getgrnam("wheel").gr_mem
        web_mitglieder = grp.getgrnam(APP_USER).gr_mem
    except KeyError:
        return
    os.makedirs(SITES_ROOT, exist_ok=True)
    os.chown(SITES_ROOT, web.pw_uid, web.pw_gid)
    marke = os.path.join(STATE, "www-rechte-1")
    if not os.path.exists(marke):               # einmal alle vorhandenen Webseiten umstellen
        _gruppe_beschreibbar(SITES_ROOT)
        schreibe_datei(marke, "1\n", 0o600)
    else:
        os.chmod(SITES_ROOT, 0o2775)
    for name in admins:
        try:
            p = pwd.getpwnam(name)
        except KeyError:
            continue
        if p.pw_uid < 1000:
            continue
        if name not in web_mitglieder:
            run(["usermod", "-aG", APP_USER, name], timeout=30)
        link = os.path.join(p.pw_dir, "www")
        if os.path.isdir(p.pw_dir) and not os.path.lexists(link):
            try:
                os.symlink(SITES_ROOT, link)
                os.lchown(link, p.pw_uid, p.pw_gid)
            except OSError:
                pass


def _unterordner_anlegen(daten, seiten):
    """Anwendung in einem Unterordner einer vorhandenen Webseite (z. B. creaos.duckdns.org/forum)."""
    eltern = next((x for x in seiten if x["name"] == daten.get("eltern")), None)
    if not eltern or not unterordner_moeglich(eltern):
        raise Fehler(tr("Diese Webseite kann keine Anwendung in einem Unterordner aufnehmen."))
    pfad = str(daten.get("pfad", "")).strip().strip("/").lower()
    if not PFAD_RE.match(pfad):
        raise Fehler(tr("Der Unterordner darf nur Kleinbuchstaben, Ziffern und Bindestriche enthalten (z. B. forum)."))
    adresse = f"{eltern['adresse']}/{pfad}"
    ordner = os.path.join(_ordner(eltern["name"], seiten), pfad)
    if any(x["adresse"] == adresse for x in seiten):
        raise Fehler(tr("Für diese Adresse gibt es schon eine Webseite."))
    if os.path.exists(ordner) and os.listdir(ordner):
        raise Fehler(tr("Im Ordner „{v0}“ der Webseite liegen schon Dateien.", v0=pfad))
    art = daten.get("art")
    if art not in ("statisch", "php"):
        raise Fehler(tr("In einem Unterordner gehen nur statische Seiten und PHP."))
    if art == "php":
        rc, _ = run(["rpm", "-q", "php-fpm"], timeout=15)
        if rc != 0:
            raise Fehler(tr("Für PHP-Seiten bitte zuerst PHP im Shop installieren."))
    name = pruefe_name(f"{eltern['name']}-{pfad}"[:40].strip("-"), "Kurzname")
    if any(x["name"] == name for x in seiten):
        name = f"{name}-{len(seiten) + 1}"
    s = {"name": name, "adresse": adresse, "art": art, "https": eltern.get("https", True), "aktiv": True,
         "angelegt": int(time.time()), "eltern": eltern["name"], "pfad": pfad}
    if daten.get("anwendung"):
        s["anwendung"] = str(daten["anwendung"])
        s["gesperrt"] = [str(x) for x in daten.get("gesperrt", []) if re.match(r"^/[A-Za-z0-9._*/-]+$", str(x))]
    os.makedirs(ordner, exist_ok=True)
    datei, inhalt = BEISPIEL[art]
    schreibe_datei(os.path.join(ordner, datei), inhalt.format(adr=adresse), 0o644)
    os.chmod(ordner, 0o755)
    _besitzer(ordner)
    _gruppe_beschreibbar(ordner)
    web_kennzeichnen(ordner)
    if daten.get("datenbank"):
        s["datenbank"] = dbmod.fuer_webseite(name.replace("-", "_"))
    seiten.append(s)
    _uebernehme_caddy(seiten)
    _speichere(seiten)
    return s


def anlegen(daten):
    seiten = lade()
    if daten.get("eltern"):
        return _unterordner_anlegen(daten, seiten)
    art = daten.get("art")
    if art not in ARTEN:
        raise Fehler(tr("Unbekannte Art der Webseite."))
    adresse = _adresse_ok(daten.get("adresse", ""))
    if any(s["adresse"] == adresse for s in seiten):
        raise Fehler(tr("Für diese Adresse gibt es schon eine Webseite."))
    name = daten.get("name") or adresse.split(".")[0].split(":")[0]
    name = pruefe_name(name.lower(), "Kurzname")
    if any(s["name"] == name for s in seiten):
        name = f"{name}-{len(seiten) + 1}"
    s = {"name": name, "adresse": adresse, "art": art, "https": bool(daten.get("https", True)),
         "aktiv": True, "angelegt": int(time.time())}
    if art == "weiterleitung":
        s["ziel"] = _ziel_ok(daten.get("ziel"))
    if daten.get("anwendung") and art != "weiterleitung":
        s["anwendung"] = str(daten["anwendung"])
        s["gesperrt"] = [str(x) for x in daten.get("gesperrt", []) if re.match(r"^/[A-Za-z0-9._*/-]+$", str(x))]
    if art in ("python", "node"):
        s["port"] = _freier_port(seiten)
        s["start"] = (daten.get("start") or STANDARD_START[art]).strip()
        app_unit(s)   # prüft den Startbefehl
    if art == "php":
        rc, _ = run(["rpm", "-q", "php-fpm"], timeout=15)
        if rc != 0:
            raise Fehler(tr("Für PHP-Seiten bitte zuerst PHP im Shop installieren."))
    if art == "node":
        rc, _ = run(["rpm", "-q", "nodejs"], timeout=15)
        if rc != 0:
            raise Fehler(tr("Für Node.js-Seiten bitte zuerst Node.js im Shop installieren."))

    if art != "weiterleitung":
        ordner = _ordner(name)
        os.makedirs(ordner, exist_ok=True)
        datei, inhalt = BEISPIEL[art]
        pfad = os.path.join(ordner, datei)
        if not os.path.exists(pfad):
            schreibe_datei(pfad, inhalt.format(adr=adresse), 0o644)
        os.chmod(ordner, 0o755)
        _besitzer(ordner)
        _gruppe_beschreibbar(ordner)
        web_kennzeichnen(ordner)

    if daten.get("datenbank") and art != "weiterleitung":
        s["datenbank"] = dbmod.fuer_webseite(name.replace("-", "_"))

    seiten.append(s)
    if art in ("python", "node"):
        schreibe_datei(os.path.join(SYSTEMD_DIR, _unit_name(s)), app_unit(s), 0o644)
        run(["systemctl", "daemon-reload"])
        run(["systemctl", "enable", "--now", _unit_name(s)])
    _uebernehme_caddy(seiten)
    _speichere(seiten)
    return s


def aendern(name, daten):
    seiten = lade()
    s = next((x for x in seiten if x["name"] == name), None)
    if not s:
        raise Fehler(tr("Webseite nicht gefunden."), 404)
    if "https" in daten:
        s["https"] = bool(daten["https"])
    if "aktiv" in daten:
        s["aktiv"] = bool(daten["aktiv"])
    if "domains" in daten:
        neu = _domains_ok(daten["domains"])
        belegt = {x["adresse"] for x in seiten if x is not s} | {d for x in seiten if x is not s for d in x.get("domains", [])}
        doppelt = [d for d in neu if d in belegt or d == s["adresse"]]
        if doppelt:
            raise Fehler(tr("Die Domain {v0} gehört schon zu einer Webseite.", v0=doppelt[0]))
        s["domains"] = neu
    if "umleiten" in daten:
        s["umleiten"] = bool(daten["umleiten"]) and bool(s.get("domains"))
    if "ziel" in daten and s["art"] == "weiterleitung":
        s["ziel"] = _ziel_ok(daten["ziel"])
    if "start" in daten and s["art"] in ("python", "node"):
        s["start"] = str(daten["start"]).strip() or STANDARD_START[s["art"]]
        schreibe_datei(os.path.join(SYSTEMD_DIR, _unit_name(s)), app_unit(s), 0o644)
        run(["systemctl", "daemon-reload"])
        run(["systemctl", "restart", _unit_name(s)])
    if s["art"] in ("python", "node") and "aktiv" in daten:
        run(["systemctl", "enable" if s["aktiv"] else "disable", "--now", _unit_name(s)])
    _uebernehme_caddy(seiten)
    _speichere(seiten)
    return s


def loeschen(name, dateien_loeschen=False):
    seiten = lade()
    s = next((x for x in seiten if x["name"] == name), None)
    if not s:
        raise Fehler(tr("Webseite nicht gefunden."), 404)
    kinder = [k["adresse"] for k in seiten if k.get("eltern") == name]
    if kinder:
        raise Fehler(tr("Auf dieser Webseite liegen noch Anwendungen in Unterordnern ({v0}) – bitte zuerst diese im Shop entfernen.",
                        v0=", ".join(kinder)))
    ordner = _ordner(name, seiten)
    seiten.remove(s)
    if s["art"] in ("python", "node"):
        run(["systemctl", "disable", "--now", _unit_name(s)])
        try:
            os.unlink(os.path.join(SYSTEMD_DIR, _unit_name(s)))
        except FileNotFoundError:
            pass
        run(["systemctl", "daemon-reload"])
    _uebernehme_caddy(seiten)
    _speichere(seiten)
    if dateien_loeschen and s["art"] != "weiterleitung":
        shutil.rmtree(ordner, ignore_errors=True)


def status():
    """Webseiten mit Zustand (läuft die App, antwortet die Seite)."""
    ergebnis = []
    for s in lade():
        eintrag = dict(s)
        eintrag["ordner"] = _ordner(s["name"]) if s["art"] != "weiterleitung" else ""
        if s["art"] in ("python", "node"):
            rc, out = run(["systemctl", "is-active", _unit_name(s)], timeout=10)
            eintrag["laeuft"] = out.strip() == "active"
        else:
            rc, out = run(["systemctl", "is-active", "caddy"], timeout=10)
            eintrag["laeuft"] = out.strip() == "active" and s.get("aktiv", True)
        ergebnis.append(eintrag)
    return ergebnis


def app_protokoll(name):
    s = next((x for x in lade() if x["name"] == name), None)
    if not s:
        raise Fehler(tr("Webseite nicht gefunden."), 404)
    if s["art"] in ("python", "node"):
        _, out = run(["journalctl", "-u", _unit_name(s), "-n", "120", "--no-pager", "-o", "short-iso"], timeout=20)
        return out
    _, out = run(["journalctl", "-u", "caddy", "-n", "3000", "--no-pager", "-o", "cat"], timeout=20)
    marke = f'"host":"{s["adresse"]}"'
    zeilen = [z for z in out.splitlines() if marke in z]
    return "\n".join(zeilen[-120:]) or tr("Noch keine Zugriffe.")


def neu_starten(name):
    s = next((x for x in lade() if x["name"] == name), None)
    if not s:
        raise Fehler(tr("Webseite nicht gefunden."), 404)
    if s["art"] in ("python", "node"):
        return AUFTRAEGE.starte(tr("{v0} neu starten", v0=s['adresse']), [["systemctl", "restart", _unit_name(s)]])
    return AUFTRAEGE.starte(tr("Caddy neu laden"), [["systemctl", "reload-or-restart", "caddy"]])
