"""Gibeon Remote – kleiner Dienst im Heimnetz: Zustand melden und Befehle vom gekoppelten Handy ausführen.

  python3 -m gibeon_remote            Dienst starten (Port 47110)

Läuft als Benutzerdienst (gibeon-remote.service) nur für Konten, die ein Handy gekoppelt haben.
"""
import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import kern

MAX_INHALT = 4096


class Dienst(BaseHTTPRequestHandler):
    server_version = "GibeonRemote/1"
    pruefer = kern.Pruefer(kern.geheimnis_von)

    def log_message(self, fmt, *args):   # nur Fehler ins Protokoll
        pass

    def _antwort(self, status, daten):
        roh = json.dumps(daten, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(roh)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(roh)

    def _bearbeite(self, methode):
        laenge = int(self.headers.get("Content-Length") or 0)
        if laenge > MAX_INHALT:
            return self._antwort(413, {"fehler": "zu groß"})
        inhalt = self.rfile.read(laenge) if laenge else b""
        pfad = self.path.split("?", 1)[0]
        if methode == "GET" and pfad == "/hallo":
            # Ohne Anmeldung: nur, dass hier Gibeon Remote läuft (für die Suche im Heimnetz)
            return self._antwort(200, {"typ": "gibeon-remote", "v": kern.VERSION})
        gid = self.pruefer.pruefe(self.headers, methode, pfad, inhalt)
        if not gid:
            time.sleep(0.5)
            return self._antwort(401, {"fehler": "nicht gekoppelt"})
        try:
            daten = json.loads(inhalt or b"{}")
        except ValueError:
            daten = {}
        if not isinstance(daten, dict):
            daten = {}
        kern.merke_kontakt(gid, daten.get("handy"))
        if methode == "GET" and pfad == "/status":
            return self._antwort(200, kern.zustand())
        if methode == "POST" and pfad == "/aktion":
            was = str(daten.get("was", ""))
            if was == kern.ENTSPERREN and not kern.entsperren_erlaubt():
                return self._antwort(403, {"fehler": "Entsperren ist am PC ausgeschaltet (Systemsteuerung › Gibeon Remote)"})
            if was not in kern.AKTIONEN and was != kern.ENTSPERREN:
                return self._antwort(400, {"fehler": "unbekannte Aktion"})
            try:
                # kurz warten, damit die Antwort noch ankommt, bevor der PC ausgeht
                threading.Timer(0.6 if was in ("herunterfahren", "neustart", "schlafen") else 0,
                                lambda: kern.fuehre_aus(was)).start()
            except Exception as e:  # noqa: BLE001
                return self._antwort(500, {"fehler": str(e)})
            return self._antwort(200, {"ok": True, "was": was})
        if methode == "POST" and pfad == "/hallo":
            return self._antwort(200, {"ok": True, "name": kern.rechnername()})
        return self._antwort(404, {"fehler": "unbekannt"})

    def do_GET(self):  # noqa: N802
        self._bearbeite("GET")

    def do_POST(self):  # noqa: N802
        self._bearbeite("POST")


def starte(host="0.0.0.0", port=kern.PORT):
    httpd = ThreadingHTTPServer((host, port), Dienst)
    httpd.daemon_threads = True
    print(f"Gibeon Remote hört auf Port {port}", flush=True)
    httpd.serve_forever()


def main():
    if "--selftest" in sys.argv:
        g = {"id": "test", "geheimnis": "abc"}
        text = kern.kopplungs_text(g, name="Test", adressen=["192.168.4.35"], mac="aa:bb:cc:dd:ee:ff")
        assert kern.lies_kopplungs_text(text)["mac"] == "aa:bb:cc:dd:ee:ff"
        assert kern.qr_svg(text).startswith("<svg")
        print("Gibeon Remote: Selbsttest bestanden")
        return 0
    starte()
    return 0


if __name__ == "__main__":
    sys.exit(main())
