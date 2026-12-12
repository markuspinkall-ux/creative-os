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

from .util import AUFTRAEGE, ETC, Fehler, run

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
    {"id": "java", "name": "Java", "kurz": "Jv", "art": tr("Sprachen"), "pakete": ["java-21-openjdk-headless"],
     "pruef": "java-21-openjdk-headless", "version": ["java", "-version"],
     "text": tr("OpenJDK 21 für Java-Anwendungen und Minecraft-Server.")},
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
]

_NACH_ID = {e["id"]: e for e in KATALOG}


def eintrag(eid):
    e = _NACH_ID.get(eid)
    if not e:
        raise Fehler(tr("Diese Erweiterung gibt es nicht."), 404)
    return e


def installiert(e):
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
    rc, out = run(e["version"], timeout=15)
    if rc != 0:
        return ""
    m = re.search(r"\d+(\.\d+)+", out)
    return m.group(0) if m else ""


def liste():
    ergebnis = []
    vor = _vorgemerkt()
    for e in KATALOG:
        drin = installiert(e)
        ergebnis.append({
            "id": e["id"], "name": e["name"], "kurz": e["kurz"], "art": e["art"], "text": e["text"],
            "installiert": drin, "grund": bool(e.get("grund")), "version": version(e) if drin else "",
            "nach_neustart": (not drin) and any(p in vor for p in e["pakete"]),
            "braucht": e.get("braucht", ""),
        })
    return ergebnis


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


def installiere(eid):
    e = eintrag(eid)
    if e.get("braucht") and not installiert(eintrag(e["braucht"])):
        raise Fehler(f"Bitte zuerst {eintrag(e['braucht'])['name']} installieren.")
    schritte = [["rpm-ostree", "install", "--apply-live", "--idempotent", "--allow-inactive", *e["pakete"]]]
    schritte += _nach_installation(e)
    return AUFTRAEGE.starte(f"{e['name']} installieren", schritte, paket=True)


def entferne(eid):
    e = eintrag(eid)
    if e.get("grund"):
        raise Fehler(tr("{v0} gehört fest zum System.", v0=e['name']))
    schritte = []
    if e.get("dienst"):
        schritte.append(["systemctl", "disable", "--now", e["dienst"]])
    schritte.append(["rpm-ostree", "uninstall", *e["pakete"]])

    def hinweis(log):
        log("\nWird beim nächsten Neustart vollständig entfernt.\n")
    schritte.append(hinweis)
    return AUFTRAEGE.starte(f"{e['name']} entfernen", schritte, paket=True)
