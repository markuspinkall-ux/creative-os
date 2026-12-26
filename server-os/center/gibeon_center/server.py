"""HTTP-Server des Gibeon Server Center (nur Python-Standardbibliothek)."""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text
import base64
import ipaddress
import json
import mimetypes
import os
import re
import time
from http import cookies
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import auth, db, files, freigaben, ftpzugang, remote, scripts, shop, sites, system
from .util import AUFTRAEGE, SHARE, Fehler

WEB = os.environ.get("GIBEON_WEB", os.path.join(SHARE, "web"))
PORT = int(os.environ.get("GIBEON_PORT", "8770"))
COOKIE = "gibeon_sitzung"
MAX_BODY = 300 * 1024 * 1024

ROUTEN = []


def route(methode, muster, offen=False):
    def deko(fn):
        ROUTEN.append((methode, re.compile("^" + muster + "$"), fn, offen))
        return fn
    return deko


# --- Anmeldung ---------------------------------------------------------------

@route("GET", "/api/zustand", offen=True)
def zustand(h, q, b):
    return {"eingerichtet": auth.eingerichtet(), "angemeldet": h.angemeldet(), "lokal": h.lokal(),
            "system": system.os_release().get("PRETTY_NAME", tr("Gibeon OS Server")), "hostname": os.uname().nodename}


@route("POST", "/api/einrichten", offen=True)
def einrichten(h, q, b):
    if auth.eingerichtet():
        raise Fehler(tr("Das Server Center ist schon eingerichtet."), 409)
    if not h.lokal() and str(b.get("code", "")).strip() != auth.einrichtungscode():
        time.sleep(1)
        raise Fehler(tr("Der Einrichtungscode stimmt nicht. Er steht am Bildschirm des Servers."), 403)
    auth.setze_passwort(b.get("passwort"))
    token, dauer = auth.neue_sitzung(lang=h.lokal())
    h.neues_cookie = (token, dauer)
    return {"ok": True}


@route("POST", "/api/anmelden", offen=True)
def anmelden(h, q, b):
    ip = h.client_address[0]
    if auth.zu_viele_versuche(ip):
        raise Fehler(tr("Zu viele Versuche. Bitte 5 Minuten warten."), 429)
    if not auth.pruefe_passwort(b.get("passwort")):
        auth.fehlversuch(ip)
        time.sleep(1)
        raise Fehler(tr("Das Passwort stimmt nicht."), 403)
    token, dauer = auth.neue_sitzung(lang=bool(b.get("angemeldet_bleiben")))
    h.neues_cookie = (token, dauer)
    return {"ok": True}


@route("POST", "/api/abmelden")
def abmelden(h, q, b):
    auth.abmelden(h.token())
    h.neues_cookie = ("", 0)
    return {"ok": True}


@route("POST", "/api/passwort")
def passwort(h, q, b):
    if not auth.pruefe_passwort(b.get("alt")):
        raise Fehler(tr("Das bisherige Passwort stimmt nicht."), 403)
    auth.setze_passwort(b.get("neu"))
    token, dauer = auth.neue_sitzung(lang=h.lokal())
    h.neues_cookie = (token, dauer)
    return {"ok": True}


# --- Übersicht und Aufträge ----------------------------------------------------

@route("GET", "/api/uebersicht")
def uebersicht(h, q, b):
    return {"auslastung": system.auslastung(), "dienste": system.dienste(), "webseiten": sites.status(),
            "skripte": scripts.status(), "geraet": system.geraet(), "ftp": ftpzugang.status()}


@route("GET", "/api/ftp/passwort")
def ftp_passwort(h, q, b):
    return ftpzugang.passwort()


@route("POST", "/api/ftp/einrichten")
def ftp_einrichten(h, q, b):
    """Einrichten oder neues zufälliges Passwort."""
    return ftpzugang.einrichten()


@route("GET", "/api/auftrag/([0-9a-f]+)")
def auftrag(h, q, b, jid):
    job = AUFTRAEGE.hole(jid)
    if not job:
        raise Fehler(tr("Auftrag nicht gefunden."), 404)
    return job


# --- Shop ----------------------------------------------------------------------

@route("GET", "/api/shop")
def shop_liste(h, q, b):
    return shop.liste()


@route("POST", "/api/shop/([a-z0-9-]+)/installieren")
def shop_installieren(h, q, b, eid):
    return {"auftrag": shop.installiere(eid, b if isinstance(b, dict) else {})}


@route("POST", "/api/shop/([a-z0-9-]+)/aktualisieren")
def shop_aktualisieren(h, q, b, eid):
    return {"auftrag": shop.aktualisiere(eid)}


@route("POST", "/api/shop/([a-z0-9-]+)/entfernen")
def shop_entfernen(h, q, b, eid):
    return {"auftrag": shop.entferne(eid)}


# --- Webseiten -----------------------------------------------------------------

@route("GET", "/api/webseiten")
def webseiten(h, q, b):
    return sites.status()


@route("POST", "/api/webseiten")
def webseite_neu(h, q, b):
    return sites.anlegen(b)


@route("POST", "/api/webseiten/([a-z0-9-]+)")
def webseite_aendern(h, q, b, name):
    return sites.aendern(name, b)


@route("POST", "/api/webseiten/([a-z0-9-]+)/loeschen")
def webseite_loeschen(h, q, b, name):
    sites.loeschen(name, bool(b.get("dateien")))
    return {"ok": True}


@route("POST", "/api/webseiten/([a-z0-9-]+)/neustart")
def webseite_neustart(h, q, b, name):
    return {"auftrag": sites.neu_starten(name)}


@route("GET", "/api/webseiten/([a-z0-9-]+)/protokoll")
def webseite_protokoll(h, q, b, name):
    return {"text": sites.app_protokoll(name)}


# --- Skripte -------------------------------------------------------------------

@route("GET", "/api/skripte")
def skripte(h, q, b):
    return scripts.status()


@route("POST", "/api/skripte")
def skript_speichern(h, q, b):
    return scripts.speichern(b)


@route("GET", "/api/skripte/([a-z0-9-]+)")
def skript_inhalt(h, q, b, name):
    return {"inhalt": scripts.inhalt(name)}


@route("POST", "/api/skripte/([a-z0-9-]+)/starten")
def skript_starten(h, q, b, name):
    return {"auftrag": scripts.starten(name)}


@route("POST", "/api/skripte/([a-z0-9-]+)/loeschen")
def skript_loeschen(h, q, b, name):
    scripts.loeschen(name)
    return {"ok": True}


@route("GET", "/api/skripte/([a-z0-9-]+)/protokoll")
def skript_protokoll(h, q, b, name):
    return {"text": scripts.protokoll(name)}


# --- Datenbanken ---------------------------------------------------------------

@route("GET", "/api/db")
def db_uebersicht(h, q, b):
    st = db.status()
    if not st["laeuft"]:
        return {"status": st, "datenbanken": [], "benutzer": []}
    return {"status": st, "datenbanken": db.datenbanken(), "benutzer": db.benutzer()}


@route("POST", "/api/db")
def db_neu(h, q, b):
    db.neue_datenbank(b.get("name"))
    return {"ok": True}


@route("POST", "/api/db/([A-Za-z0-9_]+)/loeschen")
def db_loeschen(h, q, b, name):
    if b.get("bestaetigung") != name:
        raise Fehler(tr("Zum Löschen bitte den Namen der Datenbank eintippen."))
    db.loesche_datenbank(name)
    return {"ok": True}


@route("GET", "/api/db/([A-Za-z0-9_]+)/tabellen")
def db_tabellen(h, q, b, name):
    return db.tabellen(name)


@route("GET", "/api/db/([A-Za-z0-9_]+)/([A-Za-z0-9_]+)/daten")
def db_daten(h, q, b, name, tabelle):
    return db.daten(name, tabelle, int(q.get("seite", ["0"])[0]), int(q.get("pro_seite", ["50"])[0]))


@route("GET", "/api/db/([A-Za-z0-9_]+)/([A-Za-z0-9_]+)/struktur")
def db_struktur(h, q, b, name, tabelle):
    return db.struktur(name, tabelle)


@route("POST", "/api/db/sql")
def db_sql(h, q, b):
    return db.sql(b.get("db"), b.get("sql"))


@route("POST", "/api/db/benutzer")
def db_benutzer_neu(h, q, b):
    pw = db.neuer_benutzer(b.get("name"), b.get("passwort", ""), b.get("db", ""), b.get("rechte", "alle"))
    return {"passwort": pw}


@route("POST", "/api/db/benutzer/([A-Za-z0-9_]+)/loeschen")
def db_benutzer_loeschen(h, q, b, name):
    db.loesche_benutzer(name, b.get("host", "localhost"))
    return {"ok": True}


@route("GET", "/api/db/([A-Za-z0-9_]+)/export")
def db_export(h, q, b, name):
    h.sende_datei(db.export(name), f"{name}-{time.strftime('%Y-%m-%d')}.sql", "application/sql")
    return None


@route("POST", "/api/db/([A-Za-z0-9_]+)/import")
def db_import(h, q, b, name):
    db.importiere(name, base64.b64decode(b.get("daten", "")))
    return {"ok": True}


# --- Dateien -------------------------------------------------------------------

@route("GET", "/api/dateien/(webseiten|skripte)")
def dateien_liste(h, q, b, wurzel):
    return files.liste(wurzel, q.get("pfad", [""])[0])


@route("GET", "/api/dateien/(webseiten|skripte)/text")
def dateien_lesen(h, q, b, wurzel):
    return {"text": files.lesen(wurzel, q.get("pfad", [""])[0])}


@route("GET", "/api/dateien/(webseiten|skripte)/laden")
def dateien_laden(h, q, b, wurzel):
    pfad = files.roh(wurzel, q.get("pfad", [""])[0])
    with open(pfad, "rb") as f:
        h.sende_datei(f.read(), os.path.basename(pfad), mimetypes.guess_type(pfad)[0] or "application/octet-stream")
    return None


@route("POST", "/api/dateien/(webseiten|skripte)/schreiben")
def dateien_schreiben(h, q, b, wurzel):
    files.schreiben(wurzel, b.get("pfad"), b.get("text"), b.get("b64"))
    return {"ok": True}


@route("POST", "/api/dateien/(webseiten|skripte)/ordner")
def dateien_ordner(h, q, b, wurzel):
    files.neuer_ordner(wurzel, b.get("pfad"))
    return {"ok": True}


@route("POST", "/api/dateien/(webseiten|skripte)/rechte")
def dateien_rechte(h, q, b, wurzel):
    files.rechte(wurzel, b.get("pfad"), b.get("modus"), bool(b.get("rekursiv")))
    return {"ok": True}


@route("POST", "/api/dateien/(webseiten|skripte)/loeschen")
def dateien_loeschen(h, q, b, wurzel):
    files.loeschen(wurzel, b.get("pfad"))
    return {"ok": True}


# --- System --------------------------------------------------------------------

# --- Freigaben (Ordner im Heimnetz teilen) ----------------------------------------

# Rechte (chmod) aus dem Dateibrowser von Gibeon OS – angemeldet als Benutzer der Freigabe
# (HMAC mit Einmal-Nummer, das Passwort geht nicht über das Netz), nicht mit dem Center-Passwort.
@route("GET", "/api/dateibrowser/nummer", offen=True)
def freigaben_rechte_nummer(h, q, b):
    return freigaben.rechte_nummer()


@route("POST", "/api/dateibrowser/rechte", offen=True)
def freigaben_rechte(h, q, b):
    return freigaben.rechte_dateibrowser(b, h.client_address[0])


@route("GET", "/api/freigaben")
def freigaben_liste(h, q, b):
    return freigaben.status()


@route("POST", "/api/freigaben")
def freigabe_neu(h, q, b):
    return freigaben.anlegen(b)


@route("POST", "/api/freigaben/benutzer")
def freigabe_benutzer(h, q, b):
    return freigaben.benutzer_speichern(b)


@route("GET", "/api/freigaben/benutzer/([a-z][a-z0-9-]{0,31})/passwort")
def freigaben_benutzer_passwort(h, q, b, name):
    return freigaben.benutzer_passwort(name)


@route("POST", "/api/freigaben/benutzer/([a-z][a-z0-9-]{0,31})/loeschen")
def freigabe_benutzer_loeschen(h, q, b, name):
    return freigaben.benutzer_loeschen(name)


@route("POST", "/api/freigaben/([a-z0-9-]+)")
def freigabe_aendern(h, q, b, name):
    return freigaben.aendern(name, b)


@route("POST", "/api/freigaben/([a-z0-9-]+)/loeschen")
def freigabe_loeschen(h, q, b, name):
    return freigaben.loeschen(name, bool(b.get("dateien")))


@route("GET", "/api/system")
def system_info(h, q, b):
    return {"geraet": system.geraet(), "updates": system.update_stand(), "sicherheit": system.sicherheit(),
            "neuerungen": system.neuerungen()}


@route("POST", "/api/system/update/pruefen")
def update_pruefen(h, q, b):
    return {"auftrag": system.update_pruefen()}


@route("POST", "/api/system/update/installieren")
def update_installieren(h, q, b):
    return {"auftrag": system.update_installieren()}


@route("POST", "/api/system/kanal")
def kanal(h, q, b):
    return {"auftrag": system.kanal_wechseln(b.get("kanal"))}


@route("POST", "/api/system/auto-neustart")
def auto_neustart(h, q, b):
    system.setze_auto_neustart(bool(b.get("an")))
    return {"ok": True}


@route("POST", "/api/system/ssh")
def ssh(h, q, b):
    system.setze_ssh(bool(b.get("an")))
    return {"ok": True}


# --- Gibeon Remote (PCs per Handy wecken) -----------------------------------------------------

def _remote_vorschlag():
    for s in sites.lade():
        if s.get("aktiv", True) and not s.get("eltern"):
            return ("https://" if s.get("https") else "http://") + sites.haupt_adresse(s)
    return ""


@route("GET", "/api/remote")
def remote_zustand(h, q, b):
    return {"adresse": _remote_vorschlag()}


@route("POST", "/api/remote/qr")
def remote_qr(h, q, b):
    return remote.kopplung(b.get("adresse"))


@route("POST", "/api/remote/app")
def remote_app(h, q, b):
    return remote.app_download(b.get("adresse"))


@route("POST", "/api/remote/neu")
def remote_neu(h, q, b):
    remote.schluessel(neu=True)
    return remote.kopplung(b.get("adresse"))


@route("POST", "/api/system/port")
def port(h, q, b):
    system.oeffne_port(b.get("port"), bool(b.get("an")))
    return {"ok": True}


@route("POST", "/api/system/hostname")
def hostname(h, q, b):
    system.setze_hostname(b.get("name"))
    return {"ok": True}


@route("GET", "/api/system/protokoll")
def protokoll(h, q, b):
    return {"text": system.protokoll(q.get("dienst", [""])[0])}


@route("POST", "/api/system/befehl")
def befehl(h, q, b):
    return system.befehl(b.get("befehl"))


@route("POST", "/api/system/energie")
def energie(h, q, b):
    system.energie(b.get("aktion"))
    return {"ok": True}


# --- Handler -------------------------------------------------------------------


def _web_stand():
    """Stand der Weboberfläche (Änderungszeit von app.js): ändert er sich durch ein Update, lädt ein
    noch offenes Server Center die Seite neu, statt mit alten Formularen weiterzuarbeiten."""
    try:
        return str(int(os.path.getmtime(os.path.join(WEB, "app.js"))))
    except OSError:
        return "0"

class Handler(BaseHTTPRequestHandler):
    server_version = "GibeonServerCenter"
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):  # ins Journal, aber ohne jede Abfrage
        if os.environ.get("GIBEON_LOG") == "1":
            super().log_message(fmt, *args)

    def lokal(self):
        try:
            ip = ipaddress.ip_address(self.client_address[0])
        except ValueError:
            return False
        # Über Caddy weitergereichte Anfragen gelten nie als „am Server selbst“.
        return ip.is_loopback and not self.headers.get("X-Forwarded-For") and not self.headers.get("Via")

    def token(self):
        c = cookies.SimpleCookie(self.headers.get("Cookie", ""))
        return c[COOKIE].value if COOKIE in c else ""

    def angemeldet(self):
        return auth.gueltig(self.token())

    def _antwort(self, status, daten, kopf=None):
        roh = json.dumps(daten, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(roh)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Gibeon-Stand", _web_stand())
        self._sicherheitskoepfe()
        neues = getattr(self, "neues_cookie", None)
        if neues is not None:
            token, dauer = neues
            self.send_header("Set-Cookie", f"{COOKIE}={token}; Path=/; HttpOnly; SameSite=Strict; Max-Age={dauer}")
        for k, v in (kopf or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(roh)

    def _sicherheitskoepfe(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'")

    def sende_datei(self, inhalt, dateiname, typ):
        self.send_response(200)
        self.send_header("Content-Type", typ)
        self.send_header("Content-Length", str(len(inhalt)))
        self.send_header("Content-Disposition", f"attachment; filename=\"{dateiname.replace(chr(34), '')}\"")
        self.send_header("Cache-Control", "no-store")
        self._sicherheitskoepfe()
        self.end_headers()
        self.wfile.write(inhalt)

    def _statisch(self, pfad):
        if pfad in ("", "/"):
            pfad = "/index.html"
        voll = os.path.realpath(os.path.join(WEB, pfad.lstrip("/")))
        if not voll.startswith(os.path.realpath(WEB) + os.sep) or not os.path.isfile(voll):
            voll = os.path.join(WEB, "index.html")
        with open(voll, "rb") as f:
            roh = f.read()
        typ = mimetypes.guess_type(voll)[0] or "application/octet-stream"
        if typ.startswith("text/") or typ in ("application/javascript", "image/svg+xml"):
            typ += "; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", typ)
        self.send_header("Content-Length", str(len(roh)))
        self.send_header("Cache-Control", "no-cache")
        self._sicherheitskoepfe()
        self.end_headers()
        self.wfile.write(roh)

    def _apk(self):
        """Die Android-App direkt ausliefern: feste Größe, kein Umweg – daran bleiben Handys nicht hängen."""
        pfad = remote.apk_datei()
        if not pfad:
            return self._antwort(404, {"fehler": tr("Die App ist auf dem Server noch nicht vorhanden.")})
        groesse = os.path.getsize(pfad)
        self.send_response(200)
        self.send_header("Content-Type", "application/vnd.android.package-archive")
        self.send_header("Content-Length", str(groesse))
        self.send_header("Content-Disposition", 'attachment; filename="GibeonRemote.apk"')
        self.send_header("Cache-Control", "no-cache")
        self._sicherheitskoepfe()
        self.end_headers()
        with open(pfad, "rb") as f:
            while True:
                stueck = f.read(65536)
                if not stueck:
                    break
                self.wfile.write(stueck)
        return None

    def _bearbeite(self, methode):
        self.neues_cookie = None   # die Verbindung bleibt offen – nichts von der letzten Anfrage übernehmen
        url = urlparse(self.path)
        if url.path == remote.APK_PFAD and methode == "GET":
            return self._apk()
        if url.path.startswith("/gibeon-remote/"):
            # App „Gibeon Remote“ (eigene Anmeldung per Signatur, kein Cookie)
            laenge = int(self.headers.get("Content-Length") or 0)
            if laenge > 16384:
                return self._antwort(413, {"fehler": tr("Zu groß.")})
            roh = self.rfile.read(laenge) if laenge else b""
            status, daten = remote.bearbeite(methode, url.path, self.headers, roh)
            return self._antwort(status, daten)
        if not url.path.startswith("/api/"):
            if methode != "GET":
                return self._antwort(405, {"fehler": tr("Nicht erlaubt.")})
            return self._statisch(url.path)
        q = parse_qs(url.query)
        body = {}
        if methode == "POST":
            # Schutz vor fremden Seiten: nur unsere Oberfläche setzt diesen Kopf.
            if self.headers.get("X-Gibeon") != "1":
                return self._antwort(403, {"fehler": tr("Anfrage abgelehnt.")})
            laenge = int(self.headers.get("Content-Length") or 0)
            if laenge > MAX_BODY:
                return self._antwort(413, {"fehler": tr("Zu groß.")})
            if laenge:
                try:
                    body = json.loads(self.rfile.read(laenge) or b"{}")
                except json.JSONDecodeError:
                    return self._antwort(400, {"fehler": tr("Ungültige Anfrage.")})
                if not isinstance(body, dict):
                    body = {}
        for m, muster, fn, offen in ROUTEN:
            if m != methode:
                continue
            treffer = muster.match(url.path)
            if not treffer:
                continue
            if not offen and not self.angemeldet():
                return self._antwort(401, {"fehler": tr("Bitte anmelden.")})
            try:
                ergebnis = fn(self, q, body, *treffer.groups())
            except Fehler as e:
                return self._antwort(e.status, {"fehler": e.meldung})
            except Exception as e:  # noqa: BLE001
                self.log_error(tr("Fehler in %s: %r"), url.path, e)
                return self._antwort(500, {"fehler": tr("Interner Fehler: {e}", e=e)})
            if ergebnis is None:
                return None
            return self._antwort(200, ergebnis)
        return self._antwort(404, {"fehler": tr("Unbekannte Adresse.")})

    def do_GET(self):  # noqa: N802
        self._bearbeite("GET")

    def do_POST(self):  # noqa: N802
        self._bearbeite("POST")


def starte(host="0.0.0.0", port=PORT):
    if not auth.eingerichtet():
        code = auth.einrichtungscode()
        print(f"Gibeon Server Center: noch nicht eingerichtet. Einrichtungscode: {code}", flush=True)
    # Ältere Installationen: Freigabe-Port in der Firewall nachtragen (im Hintergrund, blockiert nichts)
    import threading
    threading.Thread(target=freigaben.firewall_pruefen, daemon=True).start()
    threading.Thread(target=ftpzugang.pruefen, daemon=True).start()
    httpd = ThreadingHTTPServer((host, port), Handler)
    httpd.daemon_threads = True
    print(f"Gibeon Server Center läuft auf Port {port}", flush=True)
    httpd.serve_forever()
