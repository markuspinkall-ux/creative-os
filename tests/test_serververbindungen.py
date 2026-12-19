"""Server-Verknüpfungen im Dateimanager (FTP, FTPS, SFTP über gvfs)."""
import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("serververbindungen", ROOT / "files/creative_files/serververbindungen.py")
sv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sv)


class ServerVerbindungen(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["XDG_CONFIG_HOME"] = self.tmp.name
        os.environ["XDG_RUNTIME_DIR"] = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def test_pruefen_und_url(self):
        v = sv.pruefen("", "SFTP", "server.lan", 2222, "anna", "www/")
        self.assertEqual(v["name"], "server.lan")
        self.assertEqual(v["ordner"], "/www")
        self.assertEqual(sv.url(v), "sftp://anna@server.lan:2222/")
        self.assertEqual(sv.url(v, mit_ordner=True), "sftp://anna@server.lan:2222/www/")
        w = sv.pruefen("Seite", "ftp", "ftp.example.de", 21, "a b", "")
        self.assertEqual(sv.url(w), "ftp://a%20b@ftp.example.de/")

    def test_ganze_adresse_wird_zerlegt(self):
        v = sv.pruefen("", "ftp", "ftps://bob@host.de:990/daten", 0, "", "")
        self.assertEqual((v["protokoll"], v["host"], v["port"], v["benutzer"], v["ordner"]),
                         ("ftps", "host.de", 990, "bob", "/daten"))

    def test_fehler(self):
        for args in [("", "smb", "h", 1, "u"), ("", "ftp", "", 21, "u"), ("", "ftp", "h", 70000, "u"),
                     ("", "ftp", "h", 21, "")]:
            with self.assertRaises(sv.VerbindungsFehler):
                sv.pruefen(*args)

    def test_speichern_und_entfernen(self):
        v = sv.pruefen("Meins", "sftp", "h", 22, "u")
        sv.hinzufuegen(v)
        self.assertEqual([x["name"] for x in sv.laden()], ["Meins"])
        sv.entfernen(v["id"])
        self.assertEqual(sv.laden(), [])

    def test_alte_ftp_server_werden_uebernommen(self):
        alt = Path(self.tmp.name) / "creative-os/ftp"
        alt.mkdir(parents=True)
        (alt / "servers.json").write_text(json.dumps({
            "Webseite": {"protocol": "SFTP", "host": "web.de", "port": 22, "user": "max", "key": ""},
            "kaputt": {"protocol": "Gopher"}}))
        namen = [(v["name"], v["protokoll"], v["benutzer"]) for v in sv.laden()]
        self.assertEqual(namen, [("Webseite", "sftp", "max")])
        self.assertTrue((Path(self.tmp.name) / "creative-os/server-verknuepfungen.json").exists())

    def test_eingehaengt_erkennen(self):
        gvfs = Path(self.tmp.name) / "gvfs"
        (gvfs / "sftp:host=server.lan,port=2222,user=anna").mkdir(parents=True)
        (gvfs / "ftp:host=ftp.example.de,user=bob").mkdir()
        v = sv.pruefen("", "sftp", "server.lan", 2222, "anna")
        self.assertTrue(sv.pfad(v).endswith("user=anna"))
        self.assertIsNone(sv.pfad(sv.pruefen("", "sftp", "server.lan", 22, "anna")))
        self.assertIsNotNone(sv.pfad(sv.pruefen("", "ftp", "FTP.example.de", 21, "bob")))
        self.assertIsNone(sv.pfad(sv.pruefen("", "ftp", "ftp.example.de", 21, "eve")))

    def test_link_zuordnen(self):
        v = sv.pruefen("S", "sftp", "web.de", 22, "max")
        sv.hinzufuegen(v)
        treffer, _ = sv.zu_link("sftp://max@web.de/www")
        self.assertEqual(treffer["id"], v["id"])
        treffer, felder = sv.zu_link("ftp://anon@andere.de:2121/pub")
        self.assertIsNone(treffer)
        self.assertEqual((felder["host"], felder["port"], felder["ordner"]), ("andere.de", 2121, "/pub"))

    def test_fehlertexte(self):
        self.assertIn("Passwort", sv.fehlertext("gio: sftp://x/: Permission denied"))
        self.assertIn("nicht erreichbar", sv.fehlertext("Could not resolve hostname"))
        self.assertIn("lehnt", sv.fehlertext("Connection refused"))


if __name__ == "__main__":
    unittest.main()
