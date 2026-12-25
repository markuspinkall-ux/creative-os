"""Shop: Programmiersprachen, Datenbanken und Dienste nachinstallieren.

Das System ist schreibgeschützt (bootc). Erweiterungen werden mit rpm-ostree als zusätzliche
Pakete eingespielt – sofort nutzbar (--apply-live) und bei Updates automatisch mitgenommen.
"""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text
import json
import os
import re
import urllib.request

from . import anwendungen, webseite
from .util import AUFTRAEGE, DRY, ETC, SITES_ROOT, STATE, Fehler, lese_json, run, schreibe_datei, web_kennzeichnen

# grund: gehört fest zum System (nicht entfernbar)
KATALOG = [
    {"id": "python", "name": "Python", "kurz": "Py", "art": tr("Sprachen"), "pakete": ["python3", "python3-pip"],
     "pruef": "python3", "grund": True, "version": ["python3", "--version"],
     "text": tr("Für Skripte, Web-Apps mit Flask oder FastAPI und Automatisierung.")},
    {"id": "php", "name": "PHP", "kurz": "PHP", "art": tr("Sprachen"),
     "pakete": ["php-fpm", "php-cli", "php-mysqlnd", "php-pgsql", "php-gd", "php-mbstring", "php-xml", "php-intl", "php-opcache", "php-pecl-zip"],
     "pruef": "php-fpm", "dienst": "php-fpm", "version": ["php", "--version"],
     "text": tr("Für klassische Webseiten, WordPress und eigene Backends.")},
    {"id": "nodejs", "name": "Node.js", "kurz": "JS", "art": tr("Sprachen"), "pakete": ["nodejs", "npm"],
     "pruef": "nodejs", "version": ["node", "--version"],
     "text": tr("JavaScript auf dem Server, mit npm für Pakete.")},
    {"id": "go", "name": "Go", "kurz": "Go", "art": tr("Sprachen"), "pakete": ["golang"],
     "pruef": "golang", "version": ["go", "version"],
     "text": tr("Schnelle, kleine Server-Programme ohne Abhängigkeiten.")},
    {"id": "rust", "name": "Rust", "kurz": "Rs", "art": tr("Sprachen"), "pakete": ["rust", "cargo"],
     "pruef": "cargo", "version": ["rustc", "--version"],
     "text": tr("Mit cargo, für sichere und sehr schnelle Programme.")},
    {"id": "java", "name": "Java", "kurz": "Jv", "art": tr("Sprachen"), "pakete": ["java-25-openjdk-headless"],
     "pruef": "java-25-openjdk-headless", "version": ["java", "-version"],
     "text": tr("OpenJDK 25 für Java-Anwendungen und Minecraft-Server.")},
    {"id": "mariadb", "name": "MariaDB", "kurz": "DB", "art": tr("Datenbanken"), "pakete": ["mariadb-server"],
     "pruef": "mariadb-server", "dienst": "mariadb", "grund": True, "version": ["mariadb", "--version"],
     "text": tr("MySQL-kompatibel, mit eigener Verwaltung unter „Datenbanken“.")},
    {"id": "postgresql", "name": "PostgreSQL", "kurz": "PG", "art": tr("Datenbanken"),
     "pakete": ["postgresql-server", "postgresql-contrib"], "pruef": "postgresql-server", "dienst": "postgresql",
     "version": ["postgres", "--version"],
     "text": tr("Leistungsstarke Datenbank für größere Projekte.")},
    {"id": "valkey", "name": tr("Valkey (Redis)"), "kurz": "Rd", "art": tr("Datenbanken"), "pakete": ["valkey"],
     "pruef": "valkey", "dienst": "valkey", "version": ["valkey-server", "--version"],
     "text": tr("Schneller Zwischenspeicher, kompatibel zu Redis.")},
    {"id": "caddy", "name": "Caddy", "kurz": "Cd", "art": tr("Dienste"), "pakete": ["caddy"], "pruef": "caddy",
     "dienst": "caddy", "grund": True, "version": ["caddy", "version"],
     "text": tr("Webserver mit automatischem HTTPS und Weiterleitungen.")},
    {"id": "git", "name": "Git", "kurz": "Git", "art": tr("Dienste"), "pakete": ["git-core"], "pruef": "git-core",
     "grund": True, "version": ["git", "--version"],
     "text": tr("Webseiten und Skripte direkt aus GitHub-Repositories holen.")},
    {"id": "composer", "name": "Composer", "kurz": "Cp", "art": tr("Dienste"), "pakete": ["composer"],
     "pruef": "composer", "braucht": "php", "version": ["composer", "--version", "--no-ansi"],
     "text": tr("Paketverwaltung für PHP-Projekte (z. B. Laravel).")},
    # Eigenes Spiel: kommt direkt aus GitHub und läuft als Dienst auf Port 3000
    {"id": "funracer", "name": "Fun-Racer", "kurz": "FR", "art": tr("Spiele"), "braucht": "nodejs",
     "spiel": {"repo": "markuspinkall-ux/funracer", "zweig": "main", "port": 3000,
               "dateien": ["index.html", "server.js", "start.sh", "install.sh"]},
     "text": tr("Eigenes Kart-Spiel mit Anmeldung, Lobby und Streckenbau. Läuft auf Port 3000 und holt Updates aus GitHub.")},
]

_NACH_ID = {e["id"]: e for e in KATALOG}

# Eigene Spiele stehen nicht im öffentlichen Katalog, sondern nur auf dem eigenen Server in
# www/gibeon-spiele.json, z. B. {"meinspiel": {"name": "Mein Spiel", "repo": "konto/repo", "port": 3000}}.
# Sie kommen direkt aus GitHub und laufen als eigener Dienst auf ihrem Port.
EIGENE_SPIELE = os.path.join(SITES_ROOT, "gibeon-spiele.json")
_SPIEL_DATEIEN = ["index.html", "server.js", "start.sh", "install.sh"]


def eigene_spiele():
    daten = lese_json(EIGENE_SPIELE, {})
    if not isinstance(daten, dict):
        return []
    spiele = []
    for sid, d in daten.items():
        if not isinstance(d, dict) or sid in _NACH_ID or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,30}", sid):
            continue
        repo, port = str(d.get("repo", "")), d.get("port")
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo) or ".." in repo:
            continue
        if not isinstance(port, int) or not 1024 <= port <= 65535 or port == 8770:
            continue
        zweig = str(d.get("zweig", "main"))
        if not re.fullmatch(r"[A-Za-z0-9_./-]+", zweig) or ".." in zweig:
            continue
        name = str(d.get("name") or sid)[:40]
        spiele.append({"id": sid, "name": name, "kurz": name[:2], "art": tr("Spiele"), "braucht": "nodejs",
                       "spiel": {"repo": repo, "zweig": zweig, "port": port, "dateien": _SPIEL_DATEIEN},
                       "text": str(d.get("text") or tr("Eigenes Spiel aus GitHub, läuft auf Port {v0}.", v0=port))[:200]})
    return spiele


def eintrag(eid):
    e = _NACH_ID.get(eid) or next((x for x in eigene_spiele() if x["id"] == eid), None)
    if not e:
        raise Fehler(tr("Diese Erweiterung gibt es nicht."), 404)
    return e


def spiel_ordner(e):
    return os.path.join(SITES_ROOT, e["id"])


def _spiel_unit(e):
    return f"gibeon-spiel-{e['id']}.service"


def _spiel_unit_pfad(e):
    return os.path.join(ETC, "systemd", "system", _spiel_unit(e))


def installiert(e):
    if e.get("spiel"):
        return os.path.exists(_spiel_unit_pfad(e))
    # --whatprovides: Fedora benennt manche Pakete nach Version (nodejs → nodejs22/nodejs24,
    # Java ähnlich) – „nodejs“ ist dann nur noch ein Sammelname, den rpm -q nicht findet.
    rc, _ = run(["rpm", "-q", "--whatprovides", e["pruef"]], timeout=15)
    return rc == 0


def _vorgemerkt():
    """Pakete, die eine noch nicht gestartete Systemversion schon enthält (rpm-ostree konnte sie
    nicht sofort live einspielen, z. B. weil ein Update auf den Neustart wartet)."""
    rc, out = run(["rpm-ostree", "status", "--json"], timeout=30)
    if rc != 0:
        return set()
    try:
        deps = json.loads(out).get("deployments", [])
    except ValueError:
        return set()
    vor = set()
    for d in deps:
        if d.get("booted"):
            break                                   # nur Versionen vor der laufenden zählen
        vor.update(d.get("requested-packages", []) or [])
    return vor


def version(e):
    if not installiert(e):
        return ""
    if e.get("spiel"):
        sha = lese_json(os.path.join(spiel_ordner(e), "data", "version.json"), {}).get("sha") or ""
        return sha[:7]
    rc, out = run(e["version"], timeout=15)
    if rc != 0:
        return ""
    m = re.search(r"\d+(\.\d+)+", out)
    return m.group(0) if m else ""


def liste():
    ergebnis = []
    vor = _vorgemerkt()
    for e in KATALOG + eigene_spiele():
        drin = installiert(e)
        ergebnis.append({
            "id": e["id"], "name": e["name"], "kurz": e["kurz"], "art": e["art"], "text": e["text"],
            "installiert": drin, "grund": bool(e.get("grund")), "version": version(e) if drin else "",
            "nach_neustart": (not drin) and any(p in vor for p in e.get("pakete", [])),
            "braucht": e.get("braucht", ""),
            "port": e["spiel"]["port"] if e.get("spiel") else None,
        })
    return ergebnis + anwendungen.liste() + [webseite.liste_eintrag()]


def _nach_installation(e):
    """Was nach dem Einspielen eines Pakets einmalig eingerichtet werden muss."""
    schritte = []
    if e["id"] == "php":
        def php_fuer_caddy(log):
            # php-fpm soll auch Anfragen von Caddy annehmen
            pfad = os.path.join(ETC, "php-fpm.d", "www.conf")
            try:
                with open(pfad, encoding="utf-8") as f:
                    text = f.read()
            except FileNotFoundError:
                log("php-fpm-Einstellungen nicht gefunden – übersprungen.\n")
                return
            neu = re.sub(r"^;?\s*listen\.acl_users\s*=.*$", "listen.acl_users = apache,nginx,caddy", text, flags=re.M)
            if neu != text:
                with open(pfad, "w", encoding="utf-8") as f:
                    f.write(neu)
                log("php-fpm: Zugriff für Caddy freigegeben.\n")
        schritte.append(php_fuer_caddy)
    if e["id"] == "postgresql":
        schritte.append(["/bin/sh", "-c", "test -s /var/lib/pgsql/data/PG_VERSION || postgresql-setup --initdb"])
    if e.get("dienst"):
        schritte.append(["systemctl", "enable", "--now", e["dienst"]])
        if e["id"] == "php":
            schritte.append(["systemctl", "restart", "caddy"])
    return schritte


def spiel_unit(e):
    sp = e["spiel"]
    ordner = spiel_ordner(e)
    return (
        "[Unit]\n"
        f"Description=Gibeon Spiel {e['name']}\n"
        "After=network-online.target\nWants=network-online.target\n\n"
        "[Service]\n"
        "User=gibeon-web\nGroup=gibeon-web\n"
        f"WorkingDirectory={ordner}\n"
        f"Environment=PORT={sp['port']} GITHUB_REPO={sp['repo']} GITHUB_BRANCH={sp['zweig']}\n"
        "ExecStart=/usr/bin/node server.js\n"
        # Restart=always: das Spiel beendet sich nach einem Update selbst und startet so neu
        "Restart=always\nRestartSec=2\n"
        "NoNewPrivileges=yes\nProtectSystem=strict\nProtectHome=yes\nPrivateTmp=yes\n"
        f"ReadWritePaths={ordner}\n\n"
        "[Install]\nWantedBy=multi-user.target\n"
    )


def _github_holen(url, versuche=3):
    req = urllib.request.Request(url, headers={"User-Agent": "gibeon-server-center",
                                               "Accept": "application/vnd.github+json"})
    letzter = None
    for _ in range(versuche):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except Exception as ex:  # noqa: BLE001 – Netzfehler noch einmal versuchen
            letzter = ex
    raise Fehler(tr("GitHub nicht erreichbar: {v0}", v0=letzter))


def _spiel_schritte(e):
    sp = e["spiel"]
    ordner = spiel_ordner(e)

    def herunterladen(log):
        log(f"Hole {e['name']} aus github.com/{sp['repo']} …\n")
        if DRY:
            return
        info = json.loads(_github_holen(f"https://api.github.com/repos/{sp['repo']}/commits/{sp['zweig']}"))
        sha = info["sha"]
        os.makedirs(os.path.join(ordner, "data"), exist_ok=True)
        for name in sp["dateien"]:
            inhalt = _github_holen(f"https://raw.githubusercontent.com/{sp['repo']}/{sha}/{name}")
            tmp = os.path.join(ordner, f".{name}.neu")
            with open(tmp, "wb") as f:
                f.write(inhalt)
            os.chmod(tmp, 0o755 if name.endswith(".sh") else 0o644)
            os.replace(tmp, os.path.join(ordner, name))
            log(f"  {name} ({len(inhalt) // 1024} KB)\n")
        versionsdatei = os.path.join(ordner, "data", "version.json")
        alt = lese_json(versionsdatei, {})
        alt.update({"sha": sha, "nachricht": (info.get("commit", {}).get("message") or "").split("\n")[0]})
        schreibe_datei(versionsdatei, json.dumps(alt, ensure_ascii=False, indent=1), 0o644)
        log(f"Stand {sha[:7]} – Spielstände, Konten und eigene Grafiken bleiben erhalten.\n")

    def rechte(log):
        if DRY:
            return
        run(["chown", "-R", "gibeon-web:gibeon-web", ordner], timeout=120)
        run(["chmod", "700", os.path.join(ordner, "data")], timeout=20)
        web_kennzeichnen(ordner)

    def dienst(log):
        schreibe_datei(_spiel_unit_pfad(e), spiel_unit(e), 0o644)
        log(f"Dienst {_spiel_unit(e)} angelegt.\n")

    port = f"{sp['port']}/tcp"
    return [herunterladen, rechte, dienst,
            ["systemctl", "daemon-reload"],
            ["systemctl", "enable", "--now", _spiel_unit(e)],
            ["systemctl", "restart", _spiel_unit(e)],
            ["firewall-cmd", "--permanent", f"--add-port={port}"],
            ["firewall-cmd", f"--add-port={port}"]]


def _spiel_hinweis(e):
    def hinweis(log):
        log(f"\nFertig. Im Heimnetz: http://<Server-Adresse>:{e['spiel']['port']}\n"
            f"Für Spieler von außen im Router Port {e['spiel']['port']} (TCP) auf diesen Server freigeben.\n"
            "Das erste Konto, das sich im Spiel registriert, wird Admin.\n")
    return hinweis


def _paket_schritte(e):
    return [["rpm-ostree", "install", "--apply-live", "--idempotent", "--allow-inactive", *e["pakete"]]] + _nach_installation(e)


def installiere(eid, daten=None):
    if eid == webseite.ID:
        return webseite.installiere(daten)
    a = anwendungen.eintrag(eid)
    if a:
        # Anwendungen bringen fehlende Voraussetzungen (z. B. PHP) gleich mit
        noetig = eintrag(a["braucht"])
        return anwendungen.installiere(eid, daten, [] if installiert(noetig) else _paket_schritte(noetig))
    e = eintrag(eid)
    if e.get("braucht") and not installiert(eintrag(e["braucht"])):
        raise Fehler(f"Bitte zuerst {eintrag(e['braucht'])['name']} installieren.")
    if e.get("spiel"):
        if any(w.get("name") == e["id"] for w in lese_json(os.path.join(STATE, "webseiten.json"), [])):
            raise Fehler(tr("Es gibt schon eine Webseite namens „{v0}“.", v0=e["id"]))
        return AUFTRAEGE.starte(f"{e['name']} installieren", _spiel_schritte(e) + [_spiel_hinweis(e)])
    return AUFTRAEGE.starte(f"{e['name']} installieren", _paket_schritte(e), paket=True)


def aktualisiere(eid):
    """Anwendungen und die Gibeon-OS-Webseite auf die neueste Fassung von GitHub bringen."""
    if eid == webseite.ID:
        return webseite.aktualisiere()
    if anwendungen.eintrag(eid):
        return anwendungen.aktualisiere(eid)
    raise Fehler(tr("Das lässt sich hier nicht aktualisieren."))


def entferne(eid):
    if eid == webseite.ID:
        return webseite.entferne()
    if anwendungen.eintrag(eid):
        return anwendungen.entferne(eid)
    e = eintrag(eid)
    if e.get("grund"):
        raise Fehler(tr("{v0} gehört fest zum System.", v0=e['name']))
    if e.get("spiel"):
        def unit_weg(log):
            try:
                os.unlink(_spiel_unit_pfad(e))
            except FileNotFoundError:
                pass

        def hinweis(log):
            log(f"\nDienst entfernt. Die Spieldaten bleiben in {spiel_ordner(e)} – "
                "eine neue Installation macht dort weiter.\n")
        port = f"{e['spiel']['port']}/tcp"
        return AUFTRAEGE.starte(f"{e['name']} entfernen", [
            ["systemctl", "disable", "--now", _spiel_unit(e)], unit_weg, ["systemctl", "daemon-reload"],
            ["firewall-cmd", "--permanent", f"--remove-port={port}"], ["firewall-cmd", f"--remove-port={port}"],
            hinweis])
    schritte = []
    if e.get("dienst"):
        schritte.append(["systemctl", "disable", "--now", e["dienst"]])
    schritte.append(["rpm-ostree", "uninstall", *e["pakete"]])

    def hinweis(log):
        log("\nWird beim nächsten Neustart vollständig entfernt.\n")
    schritte.append(hinweis)
    return AUFTRAEGE.starte(f"{e['name']} entfernen", schritte, paket=True)
