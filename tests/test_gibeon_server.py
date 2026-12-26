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
    "GIBEON_FREIGABEN": os.path.join(TMP, "freigaben"),
    "GIBEON_SHARE": os.path.join(ROOT, "server-os", "center"),
    "GIBEON_WEB": os.path.join(ROOT, "server-os", "center", "web"),
})
sys.path.insert(0, os.path.join(ROOT, "server-os", "center"))

from gibeon_center import anwendungen, auth, files, freigaben, ftpzugang, scripts, server, shop, sites, webseite  # noqa: E402
from gibeon_center.util import AUFTRAEGE  # noqa: E402
from gibeon_center.util import Fehler  # noqa: E402


class FtpZugang(unittest.TestCase):
    def test_sshd_einsperren(self):
        conf = ftpzugang.sshd_conf()
        self.assertIn("Match User www", conf)
        self.assertIn("ForceCommand internal-sftp -d /sites", conf)
        self.assertIn(f"ChrootDirectory {TMP}", conf)
        self.assertTrue(conf.rstrip().endswith("Match all"))

    def test_einrichten_und_passwort(self):
        st = ftpzugang.einrichten()
        self.assertTrue(st["eingerichtet"])
        self.assertNotIn("passwort", st)                  # Übersicht zeigt es nur auf Wunsch
        pw = ftpzugang.passwort()["passwort"]
        self.assertEqual(len(pw), 16)
        self.assertFalse(set(pw) & set("0O1lI:"))
        self.assertTrue(os.path.exists(ftpzugang.SSHD_CONF))
        ftpzugang.einrichten()
        self.assertNotEqual(ftpzugang.passwort()["passwort"], pw)
        with self.assertRaises(Fehler):
            ftpzugang.einrichten("kurz")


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


class EigeneDomains(unittest.TestCase):
    def test_domain_hoert_mit_und_leitet_um(self):
        s = {"name": "c", "adresse": "creaos.duckdns.org", "art": "statisch", "https": True,
             "domains": ["meine-seite.de", "www.meine-seite.de"], "umleiten": True}
        block = sites.caddy_block(s)
        self.assertTrue(block.startswith("creaos.duckdns.org, meine-seite.de, www.meine-seite.de {"))
        self.assertIn("@nicht_haupt not host meine-seite.de", block)
        self.assertIn("redir @nicht_haupt https://meine-seite.de{uri} 308", block)
        self.assertEqual(sites.haupt_adresse(s), "meine-seite.de")

    def test_ohne_umleiten_beide_adressen(self):
        block = sites.caddy_block({"name": "c", "adresse": "c.duckdns.org", "art": "statisch", "https": True,
                                   "domains": ["c.de"], "umleiten": False})
        self.assertIn("c.duckdns.org, c.de {", block)
        self.assertNotIn("redir @nicht_haupt", block)

    def test_domains_pruefen(self):
        self.assertEqual(sites._domains_ok("https://Meine-Seite.de/\nwww.meine-seite.de, meine-seite.de"),
                         ["meine-seite.de", "www.meine-seite.de"])
        with self.assertRaises(Fehler):
            sites._domains_ok("kaputt..de")


class Shop(unittest.TestCase):
    def test_katalog(self):
        ids = [e["id"] for e in shop.KATALOG]
        self.assertEqual(len(ids), len(set(ids)))
        for e in shop.KATALOG:
            if e.get("spiel"):
                self.assertTrue(e["spiel"]["repo"] and e["spiel"]["port"] and e["text"], e["id"])
            else:
                self.assertTrue(e["pakete"] and e["pruef"] and e["text"], e["id"])
            if e.get("braucht"):
                self.assertIn(e["braucht"], ids)

    def test_eigene_spiele(self):
        fr = shop.eintrag("funracer")                                   # fest im Katalog
        self.assertEqual(fr["spiel"]["port"], 3000)
        self.assertEqual(shop.eigene_spiele(), [])
        os.makedirs(os.path.dirname(shop.EIGENE_SPIELE), exist_ok=True)
        with open(shop.EIGENE_SPIELE, "w") as f:
            json.dump({"meinspiel": {"name": "Mein Spiel", "repo": "konto/meinspiel", "port": 3000},
                       "funracer": {"repo": "a/b", "port": 3005},
                       "boese": {"repo": "a/b; rm -rf /", "port": 3001},
                       "../x": {"repo": "a/b", "port": 3002},
                       "center": {"repo": "a/b", "port": 8770}}, f)
        try:
            self.assertEqual([e["id"] for e in shop.eigene_spiele()], ["meinspiel"])
            e = shop.eintrag("meinspiel")
            self.assertEqual(e["braucht"], "nodejs")
            unit = shop.spiel_unit(e)
            self.assertIn("Environment=PORT=3000 GITHUB_REPO=konto/meinspiel", unit)
            self.assertIn("Restart=always", unit)                 # Update im Spiel beendet den Prozess
            self.assertIn(f"ReadWritePaths={shop.spiel_ordner(e)}", unit)
            self.assertFalse(shop.installiert(e))
            schritte = shop._spiel_schritte(e)
            self.assertIn(["firewall-cmd", "--permanent", "--add-port=3000/tcp"], [s for s in schritte if isinstance(s, list)])
            for s in schritte:                                    # Probelauf: lädt nichts, legt den Dienst an
                if callable(s):
                    s(lambda text: None)
            self.assertTrue(shop.installiert(e))
            os.unlink(shop._spiel_unit_pfad(e))
        finally:
            os.unlink(shop.EIGENE_SPIELE)

    def test_grundsystem_nicht_entfernbar(self):
        with self.assertRaises(Fehler):
            shop.entferne("caddy")

    def test_erkennung_sammelname_und_neustart(self):
        """nodejs ist nur ein Sammelname (nodejs22 …): erkannt per --whatprovides; was erst in der
        nächsten Systemversion steckt, heißt „nach Neustart“."""
        import json as _json
        aufrufe = []
        status = {"deployments": [{"booted": False, "requested-packages": ["java-25-openjdk-headless"]},
                                  {"booted": True, "requested-packages": ["php"]}]}

        def falsch_run(cmd, timeout=None, **_):
            aufrufe.append(cmd)
            if cmd[:2] == ["rpm", "-q"]:
                return (0, "nodejs22-22.1") if cmd[-1] == "nodejs" and "--whatprovides" in cmd else (1, "")
            if cmd[:2] == ["rpm-ostree", "status"]:
                return 0, _json.dumps(status)
            return 0, "v22.1.0"
        alt = shop.run
        shop.run = falsch_run
        try:
            l = {x["id"]: x for x in shop.liste()}
        finally:
            shop.run = alt
        self.assertTrue(l["nodejs"]["installiert"])
        self.assertFalse(l["java"]["installiert"])
        self.assertTrue(l["java"]["nach_neustart"])
        self.assertFalse(l["php"]["nach_neustart"])


class DateiRechte(unittest.TestCase):
    def test_rechte_setzen(self):
        files.neuer_ordner("webseiten", "seite/cgi")
        files.schreiben("webseiten", "seite/cgi/run.sh", text="echo hi\n")
        files.schreiben("webseiten", "seite/index.html", text="<h1>x</h1>")
        files.rechte("webseiten", "seite/index.html", "644")
        eintrag = {e["name"]: e for e in files.liste("webseiten", "seite")["eintraege"]}
        self.assertEqual(eintrag["index.html"]["modus"], "644")
        files.rechte("webseiten", "seite/cgi", "0775", rekursiv=True)
        self.assertEqual(files.liste("webseiten", "seite/cgi")["eintraege"][0]["modus"], "775")
        for falsch in ("4755", "999", "rwx", "", "7777", "75"):
            with self.assertRaises(Fehler):
                files.rechte("webseiten", "seite/index.html", falsch)
        with self.assertRaises(Fehler):
            files.rechte("webseiten", "", "777")                     # Hauptordner nicht
        with self.assertRaises(Fehler):
            files.rechte("webseiten", "../../etc/passwd", "777")     # nicht außerhalb


class Anwendungen(unittest.TestCase):
    def _warte(self, jid):
        for _ in range(200):
            job = AUFTRAEGE.hole(jid)
            if job["status"] != "laeuft":
                return job
            threading.Event().wait(0.05)
        self.fail("Auftrag läuft zu lange")

    def test_forum_im_shop(self):
        forum = next(x for x in shop.liste() if x["id"] == "klassik-neo-forum")
        self.assertTrue(forum["anwendung"])
        self.assertFalse(forum["installiert"])
        self.assertIn(anwendungen.KATALOG[0]["braucht"], [e["id"] for e in shop.KATALOG])

    def test_angaben_werden_geprueft(self):
        gut = {"adresse": "forum.duckdns.org", "admin": "markus", "email": "m@example.org", "passwort": "geheim123"}
        for falsch in ({"admin": "ma"}, {"email": "keine-mail"}, {"passwort": "kurz"}, {"adresse": "forum duckdns"}):
            with self.assertRaises(Fehler):
                shop.installiere("klassik-neo-forum", {**gut, **falsch})

    def test_installieren_und_entfernen(self):
        jid = shop.installiere("klassik-neo-forum", {"adresse": "forum.duckdns.org", "forum": "Gibeon",
                                                     "admin": "markus", "email": "m@example.org", "passwort": "geheim123"})
        job = self._warte(jid)
        self.assertEqual(job["status"], "fertig", job["log"])
        s = next(x for x in sites.lade() if x["adresse"] == "forum.duckdns.org")
        self.assertEqual((s["art"], s["anwendung"]), ("php", "klassik-neo-forum"))
        self.assertTrue(s["datenbank"])
        ordner = os.path.join(TMP, "sites", s["name"])
        self.assertTrue(os.path.isfile(os.path.join(ordner, "index.php")))
        self.assertFalse(os.path.exists(os.path.join(ordner, "install.php")))
        caddy = open(sites.CADDY_DATEI, encoding="utf-8").read()
        self.assertIn("@gesperrt path /app/* /install/*", caddy)
        self.assertIn("respond @gesperrt 404", caddy)
        self.assertTrue(next(x for x in shop.liste() if x["id"] == "klassik-neo-forum")["installiert"])
        with self.assertRaises(Fehler):   # Adresse ist jetzt belegt
            shop.installiere("klassik-neo-forum", {"adresse": "forum.duckdns.org", "admin": "markus",
                                                   "email": "m@example.org", "passwort": "geheim123"})
        job = self._warte(shop.entferne("klassik-neo-forum"))
        self.assertEqual(job["status"], "fertig", job["log"])
        self.assertFalse(any(x.get("anwendung") for x in sites.lade()))
        self.assertFalse(os.path.exists(ordner))

    def test_im_unterordner_einer_webseite(self):
        """Forum unter creaos.duckdns.org/forum – ohne eigene DuckDNS-Adresse."""
        haupt = sites.anlegen({"art": "statisch", "adresse": "creaos.duckdns.org", "https": True})
        try:
            jid = shop.installiere("klassik-neo-forum", {"eltern": haupt["name"], "pfad": "forum", "forum": "Gibeon",
                                                         "admin": "markus", "email": "m@example.org", "passwort": "geheim123"})
            job = self._warte(jid)
            self.assertEqual(job["status"], "fertig", job["log"])
            self.assertIn("creaos.duckdns.org/forum", job["log"])
            s = next(x for x in sites.lade() if x.get("anwendung"))
            self.assertEqual((s["adresse"], s["eltern"], s["pfad"]), ("creaos.duckdns.org/forum", haupt["name"], "forum"))
            ordner = os.path.join(TMP, "sites", haupt["name"], "forum")
            self.assertTrue(os.path.isfile(os.path.join(ordner, "index.php")))
            self.assertTrue(os.path.isfile(os.path.join(TMP, "sites", haupt["name"], "index.html")))   # Hauptseite bleibt
            caddy = open(sites.CADDY_DATEI, encoding="utf-8").read()
            self.assertEqual(caddy.count("creaos.duckdns.org"), 1)                       # kein eigener Block
            self.assertIn("redir /forum /forum/ 308", caddy)
            self.assertIn("@unter_forum path /forum/app/* /forum/install/*", caddy)
            self.assertIn("php_fastcgi /forum/* unix//run/php-fpm/www.sock", caddy)      # PHP nur im Forum
            with self.assertRaises(Fehler):          # Hauptseite lässt sich nicht löschen, solange das Forum drin liegt
                sites.loeschen(haupt["name"])
            with self.assertRaises(Fehler):          # gleicher Unterordner ist belegt
                shop.installiere("klassik-neo-forum", {"eltern": haupt["name"], "pfad": "forum", "admin": "markus",
                                                       "email": "m@example.org", "passwort": "geheim123"})
            for falsch in ("Forum!", "../x", "", "a/b"):
                with self.assertRaises(Fehler, msg=falsch):
                    shop.installiere("klassik-neo-forum", {"eltern": haupt["name"], "pfad": falsch, "admin": "markus",
                                                           "email": "m@example.org", "passwort": "geheim123"})
            job = self._warte(shop.entferne("klassik-neo-forum"))
            self.assertEqual(job["status"], "fertig", job["log"])
            self.assertFalse(os.path.exists(ordner))
            self.assertTrue(os.path.isfile(os.path.join(TMP, "sites", haupt["name"], "index.html")))
        finally:
            sites.loeschen(haupt["name"], dateien_loeschen=True)

    def test_forum_aktualisieren_behaelt_zugangsdaten(self):
        jid = shop.installiere("klassik-neo-forum", {"adresse": "forum2.duckdns.org", "forum": "Gibeon",
                                                     "admin": "markus", "email": "m@example.org", "passwort": "geheim123"})
        self.assertEqual(self._warte(jid)["status"], "fertig")
        s = next(x for x in sites.lade() if x["adresse"] == "forum2.duckdns.org")
        ordner = os.path.join(TMP, "sites", s["name"])
        with open(os.path.join(ordner, "config.php"), "w", encoding="utf-8") as f:
            f.write("<?php // Zugangsdaten\n")
        try:
            self.assertTrue(next(x for x in shop.liste() if x["id"] == "klassik-neo-forum")["aktualisierbar"])
            job = self._warte(shop.aktualisiere("klassik-neo-forum"))
            self.assertEqual(job["status"], "fertig", job["log"])
            self.assertEqual(open(os.path.join(ordner, "config.php"), encoding="utf-8").read(), "<?php // Zugangsdaten\n")
            self.assertEqual(open(os.path.join(ordner, "index.php"), encoding="utf-8").read(), "neu\n")
            self.assertTrue(os.path.isfile(os.path.join(ordner, "assets", "neu.css")))
            self.assertFalse(os.path.exists(os.path.join(ordner, "install.php")))   # Installer kommt nie zurück
        finally:
            self.assertEqual(self._warte(shop.entferne("klassik-neo-forum"))["status"], "fertig")

    def test_gibeon_webseite_import(self):
        """Gibeon-OS-Webseite in creaos.duckdns.org: Forum (/forum) und eigene Dateien bleiben unangetastet."""
        haupt = sites.anlegen({"art": "statisch", "adresse": "creaos.duckdns.org", "https": True})
        ordner = os.path.join(TMP, "sites", haupt["name"])
        os.makedirs(os.path.join(ordner, "furchi"), exist_ok=True)
        with open(os.path.join(ordner, "furchi", "index.html"), "w", encoding="utf-8") as f:
            f.write("Furchi")
        try:
            eintrag = next(x for x in shop.liste() if x["id"] == "gibeon-webseite")
            self.assertTrue(eintrag["webseite"] and not eintrag["installiert"])
            jid = shop.installiere("klassik-neo-forum", {"eltern": haupt["name"], "pfad": "forum", "forum": "Gibeon",
                                                         "admin": "markus", "email": "m@example.org", "passwort": "geheim123"})
            self.assertEqual(self._warte(jid)["status"], "fertig")
            job = self._warte(shop.installiere("gibeon-webseite", {"seite": haupt["name"]}))
            self.assertEqual(job["status"], "fertig", job["log"])
            self.assertIn("<h1>Gibeon OS</h1>", open(os.path.join(ordner, "index.html"), encoding="utf-8").read())
            self.assertTrue(os.path.isfile(os.path.join(ordner, "en", "index.html")))
            self.assertTrue(os.path.isfile(os.path.join(ordner, "forum", "index.php")))      # das neue Forum bleibt
            self.assertEqual(open(os.path.join(ordner, "forum", "index.php"), encoding="utf-8").read(), "neu\n")  # Forum aktualisiert
            self.assertFalse(os.path.exists(os.path.join(ordner, "forum", "index.html")))   # altes Forum nicht übernommen
            self.assertEqual(open(os.path.join(ordner, "furchi", "index.html"), encoding="utf-8").read(), "Furchi")
            self.assertTrue(next(x for x in shop.liste() if x["id"] == "gibeon-webseite")["installiert"])
            with self.assertRaises(Fehler):
                shop.installiere("gibeon-webseite", {"seite": haupt["name"]})
            # Datei, die es in der neuen Fassung nicht mehr gibt, verschwindet beim Abgleich – eigene bleiben
            st = webseite.stand()
            os.makedirs(os.path.join(ordner, "alt"), exist_ok=True)
            with open(os.path.join(ordner, "alt", "seite.html"), "w", encoding="utf-8") as f:
                f.write("alt")
            st["dateien"] = st["dateien"] + [os.path.join("alt", "seite.html")]
            from gibeon_center.util import schreibe_json
            schreibe_json(webseite.STAND, st)
            job = self._warte(shop.aktualisiere("gibeon-webseite"))
            self.assertEqual(job["status"], "fertig", job["log"])
            self.assertFalse(os.path.exists(os.path.join(ordner, "alt")))
            self.assertTrue(os.path.isfile(os.path.join(ordner, "furchi", "index.html")))
            self.assertFalse(webseite.aktualisiere_jetzt(lambda t: None))   # nichts Neues auf GitHub
            job = self._warte(shop.entferne("gibeon-webseite"))
            self.assertEqual(job["status"], "fertig", job["log"])
            self.assertFalse(os.path.exists(os.path.join(ordner, "en")))
            self.assertTrue(os.path.isfile(os.path.join(ordner, "furchi", "index.html")))
            self.assertTrue(os.path.isfile(os.path.join(ordner, "forum", "index.php")))
            self.assertEqual(self._warte(shop.entferne("klassik-neo-forum"))["status"], "fertig")
        finally:
            sites.loeschen(haupt["name"], dateien_loeschen=True)

    def test_gibeon_webseite_eigene_adresse(self):
        job = self._warte(shop.installiere("gibeon-webseite", {"adresse": "gibeon.duckdns.org"}))
        self.assertEqual(job["status"], "fertig", job["log"])
        s = next(x for x in sites.lade() if x["adresse"] == "gibeon.duckdns.org")
        self.assertEqual(s["art"], "statisch")
        self.assertTrue(os.path.isfile(os.path.join(TMP, "sites", s["name"], "index.html")))
        self.assertEqual(self._warte(shop.entferne("gibeon-webseite"))["status"], "fertig")
        self.assertFalse(any(x["adresse"] == "gibeon.duckdns.org" for x in sites.lade()))

    def test_unterordner_nur_bei_seiten_mit_dateien(self):
        w = sites.anlegen({"art": "weiterleitung", "adresse": "weiter.duckdns.org", "ziel": "192.168.4.35:80"})
        try:
            with self.assertRaises(Fehler):
                shop.installiere("klassik-neo-forum", {"eltern": w["name"], "pfad": "forum", "admin": "markus",
                                                       "email": "m@example.org", "passwort": "geheim123"})
        finally:
            sites.loeschen(w["name"])


class Freigaben(unittest.TestCase):
    def test_freigabe_mit_rechten(self):
        freigaben.benutzer_speichern({"name": "familie", "passwort": "geheim123"})
        freigaben.benutzer_speichern({"name": "gast-pc", "passwort": "geheim123"})
        self.assertEqual(freigaben.benutzer_passwort("familie")["passwort"], "geheim123")
        self.assertEqual(oct(os.stat(freigaben.PASSWOERTER).st_mode & 0o777), "0o600")
        freigaben.benutzer_speichern({"name": "familie", "passwort": "neues-geheim"})
        self.assertEqual(freigaben.benutzer_passwort("familie")["passwort"], "neues-geheim")
        with self.assertRaises(Exception):
            freigaben.benutzer_passwort("gibtsnicht")
        st = freigaben.anlegen({"name": "fotos", "beschreibung": "Urlaub\n[global]",
                                "rechte": {"familie": "schreiben", "gast-pc": "lesen", "fremd": "schreiben"}})
        self.assertTrue(os.path.isdir(os.path.join(TMP, "freigaben", "fotos")))
        self.assertEqual(st["freigaben"][0]["rechte"], {"familie": "schreiben", "gast-pc": "lesen"})
        conf = open(freigaben.SMB_CONF, encoding="utf-8").read()
        self.assertIn("[fotos]", conf)
        self.assertIn("valid users = familie gast-pc", conf)
        self.assertIn("write list = familie", conf)
        self.assertIn("read only = yes", conf)
        self.assertIn("access based share enum = yes", conf)       # jeder sieht nur, was er darf
        self.assertIn("hosts allow = 127. 10. 172.16.0.0/12 192.168.", conf)
        self.assertNotIn("Urlaub\n", conf)                           # keine Zeilen einschmuggeln
        self.assertEqual(conf.count("[global]"), 1)
        # www-Ordner (Webseiten) als eigene Freigabe, nur mit Rechten; Name „www“ reserviert
        self.assertNotIn("[www]", conf)
        st = freigaben.aendern("www", {"rechte": {"familie": "schreiben", "fremd": "lesen"}})
        self.assertEqual(st["www"]["rechte"], {"familie": "schreiben"})
        conf = open(freigaben.SMB_CONF, encoding="utf-8").read()
        www = conf.split("[www]", 1)[1]
        self.assertIn(f"path = {os.path.join(TMP, 'sites')}", www)
        self.assertIn("valid users = familie", www)
        self.assertIn("write list = familie", www)
        self.assertIn("force user = gibeon-web", www)
        self.assertIn("force group = gibeon-web", www)
        with self.assertRaises(Fehler):
            freigaben.anlegen({"name": "www", "rechte": {}})
        freigaben.aendern("www", {"rechte": {}})
        self.assertNotIn("[www]", open(freigaben.SMB_CONF, encoding="utf-8").read())
        # ohne Rechte: Freigabe ist zu (leere „valid users“ hieße sonst: alle)
        freigaben.aendern("fotos", {"rechte": {}})
        self.assertIn("available = no", open(freigaben.SMB_CONF, encoding="utf-8").read())
        # Benutzer löschen nimmt ihm auch die Rechte
        freigaben.aendern("fotos", {"rechte": {"familie": "lesen"}})
        st = freigaben.benutzer_loeschen("familie")
        self.assertEqual(st["freigaben"][0]["rechte"], {})
        freigaben.loeschen("fotos", dateien=True)
        self.assertFalse(os.path.exists(os.path.join(TMP, "freigaben", "fotos")))
        freigaben.benutzer_loeschen("gast-pc")

    def test_ungueltig(self):
        for name in ("Fotos", "../x", "a b", "", "global", "benutzer"):
            with self.assertRaises(Fehler):
                freigaben.anlegen({"name": name})
        for b in ({"name": "root", "passwort": "geheim123"}, {"name": "x y", "passwort": "geheim123"},
                  {"name": "neu", "passwort": "kurz"}, {"name": "neu", "passwort": "geheim\n123"}):
            with self.assertRaises(Fehler):
                freigaben.benutzer_speichern(b)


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
