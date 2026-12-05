"""Tests für das Gibeon Server Center (laufen ohne root und ohne Systemänderungen)."""
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = tempfile.mkdtemp(prefix="gibeon-test-")
os.environ.update({
    "GIBEON_DRY": "1",
    "GIBEON_STATE": os.path.join(TMP, "state"),
    "GIBEON_SITES": os.path.join(TMP, "sites"),
    "GIBEON_ETC": os.path.join(TMP, "etc"),
    "GIBEON_SHARE": os.path.join(ROOT, "server-os", "center"),
    "GIBEON_WEB": os.path.join(ROOT, "server-os", "center", "web"),
})
sys.path.insert(0, os.path.join(ROOT, "server-os", "center"))

from gibeon_center import auth, scripts, server, shop, sites  # noqa: E402
from gibeon_center.util import Fehler  # noqa: E402


class Zeitplan(unittest.TestCase):
    def test_kalender(self):
        self.assertEqual(scripts.on_calendar("5min"), "*:0/5")
        self.assertEqual(scripts.on_calendar("stuendlich"), "hourly")
        self.assertEqual(scripts.on_calendar("taeglich", "03:00"), "*-*-* 03:00:00")
        self.assertEqual(scripts.on_calendar("woechentlich", "08:15", "mo"), "Mon *-*-* 08:15:00")
        self.assertIsNone(scripts.on_calendar("manuell"))

    def test_falsche_uhrzeit(self):
        for uhr in ("24:00", "3:00", "03:60", "03:00; rm -rf /"):
            with self.assertRaises(Fehler):
                scripts.on_calendar("taeglich", uhr)

    def test_skript_unit(self):
        s = {"name": "backup", "datei": "backup.py", "plan": "taeglich"}
        unit = scripts.service_unit(s)
        self.assertIn("ExecStart=/usr/bin/python3 ", unit)
        self.assertIn("backup/backup.py", unit)

    def test_dateiname(self):
        with self.assertRaises(Fehler):
            scripts.speichern({"datei": "../boese.sh", "inhalt": "x"})
        with self.assertRaises(Fehler):
            scripts.speichern({"datei": "ohne_endung", "inhalt": "x"})


class Webseiten(unittest.TestCase):
    def test_statisch(self):
        block = sites.caddy_block({"name": "test", "adresse": "test.duckdns.org", "art": "statisch", "https": True})
        self.assertTrue(block.startswith("test.duckdns.org {"))
        self.assertIn("file_server", block)
        self.assertNotIn("php_fastcgi", block)

    def test_php_ohne_https(self):
        block = sites.caddy_block({"name": "p", "adresse": "p.local", "art": "php", "https": False})
        self.assertTrue(block.startswith("http://p.local {"))
        self.assertIn("php_fastcgi unix//run/php-fpm/www.sock", block)

    def test_weiterleitung(self):
        block = sites.caddy_block({"name": "c", "adresse": "creaos.duckdns.org", "art": "weiterleitung",
                                   "ziel": "192.168.4.35:80", "https": True})
        self.assertIn("reverse_proxy 192.168.4.35:80", block)

    def test_app(self):
        s = {"name": "api", "adresse": "api.example.org", "art": "python", "port": 9100, "start": 'python3 "app.py"'}
        self.assertIn("reverse_proxy 127.0.0.1:9100", sites.caddy_block(s))
        unit = sites.app_unit(s)
        self.assertIn("Environment=PORT=9100", unit)
        self.assertIn('ExecStart=/bin/sh -c "python3 \\"app.py\\""', unit)
        self.assertIn("User=gibeon-web", unit)

    def test_ungueltige_adressen(self):
        for adr in ("", "a b.de", "x;y.de", "../etc", "a{b}.de", "-x.de"):
            with self.assertRaises(Fehler, msg=adr):
                sites._adresse_ok(adr)

    def test_ungueltiges_ziel(self):
        for ziel in ("", "192.168.4.35:80 {", "a b"):
            with self.assertRaises(Fehler, msg=ziel):
                sites._ziel_ok(ziel)

    def test_anlegen_und_loeschen(self):
        s = sites.anlegen({"art": "statisch", "adresse": "neu.duckdns.org", "https": True})
        self.assertEqual(s["name"], "neu")
        self.assertTrue(os.path.isfile(os.path.join(os.environ["GIBEON_SITES"], "neu", "index.html")))
        with open(sites.CADDY_DATEI, encoding="utf-8") as f:
            self.assertIn("neu.duckdns.org {", f.read())
        with self.assertRaises(Fehler):
            sites.anlegen({"art": "statisch", "adresse": "neu.duckdns.org"})
        sites.loeschen("neu", dateien_loeschen=True)
        self.assertEqual(sites.lade(), [])


class Shop(unittest.TestCase):
    def test_katalog(self):
        ids = [e["id"] for e in shop.KATALOG]
        self.assertEqual(len(ids), len(set(ids)))
        for e in shop.KATALOG:
            self.assertTrue(e["pakete"] and e["pruef"] and e["text"], e["id"])
            if e.get("braucht"):
                self.assertIn(e["braucht"], ids)

    def test_grundsystem_nicht_entfernbar(self):
        with self.assertRaises(Fehler):
            shop.entferne("caddy")


class Anmeldung(unittest.TestCase):
    def test_passwort(self):
        with self.assertRaises(Fehler):
            auth.setze_passwort("kurz")
        auth.setze_passwort("geheim1234")
        self.assertTrue(auth.pruefe_passwort("geheim1234"))
        self.assertFalse(auth.pruefe_passwort("falsch1234"))
        token, _ = auth.neue_sitzung()
        self.assertTrue(auth.gueltig(token))
        auth.abmelden(token)
        self.assertFalse(auth.gueltig(token))


class Http(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        cls.port = cls.httpd.server_address[1]
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()

    def anfrage(self, pfad, daten=None, kopf=None):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{pfad}",
                                     data=None if daten is None else json.dumps(daten).encode(),
                                     headers={"Content-Type": "application/json", **(kopf or {})})
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.read()

    def test_oberflaeche(self):
        status, body = self.anfrage("/")
        self.assertEqual(status, 200)
        self.assertIn(b"Gibeon Server Center", body)

    def test_ohne_anmeldung_gesperrt(self):
        status, _ = self.anfrage("/api/uebersicht")
        self.assertEqual(status, 401)

    def test_post_ohne_kopf_abgelehnt(self):
        status, _ = self.anfrage("/api/anmelden", {"passwort": "x"})
        self.assertEqual(status, 403)

    def test_weitergeleitet_gilt_nicht_als_lokal(self):
        status, body = self.anfrage("/api/zustand", kopf={"X-Forwarded-For": "8.8.8.8"})
        self.assertEqual(status, 200)
        self.assertFalse(json.loads(body)["lokal"])

    def test_statisch_kein_ausbruch(self):
        status, body = self.anfrage("/../../etc/passwd")
        self.assertEqual(status, 200)
        self.assertIn(b"Gibeon Server Center", body)


class Einstellungen(unittest.TestCase):
    def test_auto_neustart(self):
        from gibeon_center import system
        self.assertTrue(system.einstellungen()["auto_neustart"])
        system.setze_auto_neustart(False)
        self.assertFalse(system.einstellungen()["auto_neustart"])
        system.setze_auto_neustart(True)
        self.assertTrue(system.einstellungen()["auto_neustart"])


class Neuerungen(unittest.TestCase):
    def test_format(self):
        with open(os.path.join(ROOT, "server-os", "center", "neuerungen.json"), encoding="utf-8") as f:
            daten = json.load(f)
        self.assertTrue(daten)
        datums = [n["datum"] for n in daten]
        self.assertEqual(datums, sorted(datums, reverse=True))
        self.assertEqual(len(datums), len(set(datums)))


if __name__ == "__main__":
    unittest.main()
